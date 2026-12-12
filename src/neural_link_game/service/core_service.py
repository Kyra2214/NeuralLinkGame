"""Fachada estável entre o núcleo Python e interfaces externas (por exemplo, Kotlin).

Contrato (``API_VERSION`` 1):

- Toda chamada é ``handle(method, params)`` e devolve um dicionário JSON-serializável:
  ``{"ok": true, "result": {...}}`` ou ``{"ok": false, "error": {"type", "message"}}``.
- ``handle_json`` aceita e devolve texto JSON, para pontes que só trocam strings.
- Nenhuma exceção atravessa a fronteira; erros de validação e de execução viram ``error``.
- Experimentos avançam **uma geração por chamada**, de modo que um serviço em primeiro
  plano possa pausar, ser encerrado pelo sistema e retomar por checkpoint entre gerações.
- O estado em memória é descartável: tudo o que importa é persistido (experimentos,
  checkpoints e diário de recuperação).

O módulo não importa código de interface.
"""

from __future__ import annotations

import json
import sys
import base64
import pickle
from math import isfinite
import threading
from uuid import uuid4
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any, Callable

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Vector2
from neural_link_game.distribution.portable import PortableBundleManager
from neural_link_game.domain.phase_validation import PhaseValidator
from neural_link_game.domain.elements import ElementCatalog
from neural_link_game.domain.scenario_components import ScenarioStateComponent
from neural_link_game.domain.collider import CircleCollider
from neural_link_game.domain.rectangle_collider import RectangleCollider
from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.engine.objectives import ManualPhaseSession, ObjectiveSystem
from neural_link_game.engine.phase_loader import PhaseLoader
from neural_link_game.engine.physics import PhysicsSystem
from neural_link_game.engine.scenario import ScenarioSystem
from neural_link_game.core.execution_budget import ExecutionBudget
from neural_link_game.evolution.coordinator import EvolutionCoordinator, EvolutionCycleResult
from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.evolution.experiment_lifecycle import ExperimentDuration
from neural_link_game.evolution.population import (
    Population, PopulationFactory, enable_spatial_chat_decision,
)
from neural_link_game.lab import observability
from neural_link_game.lab.learning_analysis import analyze_experiment, goal_position
from neural_link_game.lab.repository import ExperimentRepository
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.decision import MemoryRetentionPolicy
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.world_knowledge import (
    DEFAULT_MESSAGE_TTL_ROUNDS, WorldKnowledgeMemory,
)
from neural_link_game.persistence.generation_checkpoint_repository import (
    FileGenerationCheckpointRepository,
)
from neural_link_game.persistence.experience_repository import EpisodeMemoryRepository
from neural_link_game.persistence.phase_codec import decode_phase, encode_phase
from neural_link_game.persistence.phase_gallery import PhaseGallery
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.persistence.prefab_repository import FilePrefabRepository
from neural_link_game.persistence.run_recovery import RunRecoveryJournal
from neural_link_game.persistence.lifecycle_state_repository import LifecycleStateRepository
from neural_link_game.service.grid_phase import GridPhaseError, _block, _blocks_overlap, build_grid_phase, validate_editor_key_door_pairs
from neural_link_game.service.live_run import LiveRun, TemporalLiveRun

API_VERSION = 1

# Máximo de rodadas por chamada ao vivo (a interface pede 1 por vez ou alguns lotes pequenos).
MAX_LIVE_STEPS = 500

_BUDGET_FIELDS = frozenset(item.name for item in fields(ExecutionBudget))


class ServiceError(Exception):
    """Erro de uso da API (parâmetro ausente ou inválido, sessão inexistente)."""


@dataclass(slots=True)
class _ManualTest:
    session_id: str
    phase_id: str
    revision: int
    world_width: float
    world_height: float
    agent_entity_id: str
    session: ManualPhaseSession


@dataclass(slots=True)
class _Session:
    experiment_id: str
    phase_id: str
    base_seed: int
    population: Population
    coordinator: EvolutionCoordinator
    world_knowledge: WorldKnowledgeMemory | None = None
    generations_run: int = 0
    last_cycle: dict[str, Any] | None = None
    live: LiveRun | None = None
    duration: ExperimentDuration = ExperimentDuration()
    temporal: bool = False
    # G5: cadência fixa de nascimento do modo temporal (REGRAS §8.3).
    birth_interval: int = 5


class CoreService:
    def __init__(self, project_root: str | Path) -> None:
        self.project_root = Path(project_root).expanduser().resolve()
        self.project_root.mkdir(parents=True, exist_ok=True)
        self._phases = FilePhaseRepository(self.project_root)
        self._prefabs = FilePrefabRepository(self.project_root)
        self._experiments = ExperimentRepository(self.project_root)
        self._sessions: dict[str, _Session] = {}
        self._phase_tests: dict[str, _ManualTest] = {}
        # Módulo 23: o serviço é operador/avaliador — emite a sua
        # capability para os sistemas que constrói nos playtests manuais
        # (ObjectiveSystem/PhysicsSystem assinam eventos MISSION_SECRET).
        self._evaluator_authorization = issue_evaluator_authorization()
        self._lock = threading.RLock()
        self._methods: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
            "api.info": self._api_info,
            "elements.catalog": self._elements_catalog,
            "phases.list": self._phases_list,
            "phases.gallery": self._phases_gallery,
            "phases.get": self._phases_get,
            "phases.validate": self._phases_validate,
            "phases.save": self._phases_save,
            "phases.create_from_grid": self._phases_create_from_grid,
            "phases.test.start": self._phases_test_start,
            "phases.test.move": self._phases_test_move,
            "phases.test.step": self._phases_test_step,
            "phases.test.restart": self._phases_test_restart,
            "phases.test.inspect": self._phases_test_inspect,
            "phases.test.stop": self._phases_test_stop,
            "prefabs.list": self._prefabs_list,
            "prefabs.get": self._prefabs_get,
            "prefabs.save": self._prefabs_save,
            "prefabs.delete": self._prefabs_delete,
            "bundles.export": self._bundles_export,
            "bundles.verify": self._bundles_verify,
            "bundles.import": self._bundles_import,
            "experiments.list": self._experiments_list,
            "experiments.create": self._experiments_create,
            "experiments.run_generation": self._experiments_run_generation,
            "experiments.live_step": self._experiments_live_step,
            "experiments.live_frame": self._experiments_live_frame,
            "experiments.live_abort": self._experiments_live_abort,
            "experiments.status": self._experiments_status,
            "experiments.history": self._experiments_history,
            "experiments.learning": self._experiments_learning,
            "experiments.members": self._experiments_members,
            "experiments.observations": self._experiments_observations,
            "experiments.neural_activity": self._experiments_neural_activity,
            "experiments.trajectory": self._experiments_trajectory,
            "experiments.weight_changes": self._experiments_weight_changes,
            "experiments.brain_diff": self._experiments_brain_diff,
            "experiments.provenance": self._experiments_provenance,
            "experiments.replay_spec": self._experiments_replay_spec,
            "experiments.report": self._experiments_report,
            "experiments.compare": self._experiments_compare,
            "experiments.replay": self._experiments_replay,
            "experiments.export_report": self._experiments_export_report,
            "experiments.resume": self._experiments_resume,
            "experiments.finish": self._experiments_finish,
            "experiments.delete": self._experiments_delete,
        }

    # ------------------------------------------------------------------ entrada
    def handle(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            if not isinstance(method, str) or method not in self._methods:
                raise ServiceError(f"Método desconhecido: {method!r}.")
            if params is None:
                params = {}
            if not isinstance(params, dict):
                raise ServiceError("params deve ser um objeto.")
            with self._lock:
                return {"ok": True, "result": self._methods[method](params)}
        except Exception as exc:  # fronteira: nada deve vazar como exceção
            return {"ok": False, "error": {"type": type(exc).__name__, "message": str(exc)}}

    def handle_json(self, request_json: str) -> str:
        try:
            request = json.loads(request_json)
            if not isinstance(request, dict):
                raise ServiceError("A requisição deve ser um objeto JSON.")
            response = self.handle(request.get("method"), request.get("params"))
        except Exception as exc:
            response = {"ok": False, "error": {"type": type(exc).__name__, "message": str(exc)}}
        return json.dumps(response, ensure_ascii=False, sort_keys=True)

    # ------------------------------------------------------------------ métodos
    def _api_info(self, _params: dict[str, Any]) -> dict[str, Any]:
        return {
            "api_version": API_VERSION,
            "platform": sys.platform,
            "methods": sorted(self._methods),
            "project_root": str(self.project_root),
        }

    def _elements_catalog(self, params: dict[str, Any]) -> dict[str, Any]:
        """Lista o catálogo de elementos e seus contratos de propriedades para clientes."""
        category = params.get("category")
        if category is not None and (not isinstance(category, str) or not category.strip()):
            raise ServiceError("category deve ser um texto não vazio quando informado.")
        definitions = ElementCatalog().list(category=category)
        return {
            "elements": [
                {
                    "entity_type": item.entity_type,
                    "label": item.label,
                    "category": item.category,
                    "shape": item.shape,
                    "preview_color": item.preview_color,
                    "supports_rotation": item.supports_rotation,
                    "properties": [
                        {
                            "key": spec.key,
                            "value_type": spec.value_type,
                            "required": spec.required,
                            "has_default": spec.default is not None,
                            "default": spec.default,
                            "minimum": spec.minimum,
                            "choices": list(spec.choices),
                        }
                        for spec in item.properties
                    ],
                }
                for item in definitions
            ]
        }

    def _phases_list(self, _params: dict[str, Any]) -> dict[str, Any]:
        return {"phase_ids": list(self._phases.list_phase_ids())}

    def _phases_gallery(self, params: dict[str, Any]) -> dict[str, Any]:
        include_invalid = _optional_bool(params, "include_invalid", False)
        entries = PhaseGallery(self.project_root).list_entries(include_invalid=include_invalid)
        return {"entries": [
            {
                "phase_id": item.phase_id,
                "name": item.name,
                "revision": item.revision,
                "entity_count": item.entity_count,
                "objective_count": item.objective_count,
                "valid": item.valid,
                "error": item.error,
            }
            for item in entries
        ]}

    def _phases_get(self, params: dict[str, Any]) -> dict[str, Any]:
        """Devolve o documento da fase (JSON versionado, o mesmo formato do disco)."""
        phase = self._phases.load(_required_str(params, "phase_id"))
        return {"phase_id": phase.phase_id, "document": encode_phase(phase)}

    def _phases_validate(self, params: dict[str, Any]) -> dict[str, Any]:
        """Valida um documento enviado (``document``) ou uma fase salva (``phase_id``)."""
        if "document" in params:
            phase = decode_phase(_required_str(params, "document"))
        else:
            phase = self._phases.load(_required_str(params, "phase_id"))
        result = PhaseValidator().validate(phase)
        return {
            "phase_id": phase.phase_id,
            "valid": result.is_valid,
            "issues": [
                {
                    "code": issue.code,
                    "severity": getattr(issue.severity, "value", str(issue.severity)),
                    "message": issue.message,
                    "entity_id": issue.entity_id,
                }
                for issue in result.issues
            ],
        }

    def _phases_save(self, params: dict[str, Any]) -> dict[str, Any]:
        """Salva um documento de fase válido; recusa sobrescrever sem ``overwrite=true``."""
        phase = decode_phase(_required_str(params, "document"))
        overwrite = _optional_bool(params, "overwrite", False)
        result = PhaseValidator().validate(phase)
        if not result.is_valid:
            raise ServiceError(
                "Fase inválida: " + "; ".join(issue.message for issue in result.errors)
            )
        if phase.phase_id in self._phases.list_phase_ids() and not overwrite:
            raise ServiceError(
                f"A fase {phase.phase_id!r} já existe; use overwrite=true para substituí-la."
            )
        self._phases.save(phase)
        return {"phase_id": phase.phase_id, "revision": phase.revision, "saved": True}

    def _phases_create_from_grid(self, params: dict[str, Any]) -> dict[str, Any]:
        """Cria e salva uma fase a partir do rascunho da grade (editor por toque).

        ``params``: ``name``, ``cols``, ``rows``, ``start``/``goal`` (``{"col","row"}``),
        ``blocks`` (``{"type","col","row","w","h"}``), ``phase_id`` opcional e ``overwrite``.
        Sem ``phase_id``, o identificador nasce do nome e nunca sobrescreve outra fase.
        ``reachable`` informa se há caminho livre entre A e B (aviso, não impede salvar).
        """
        existing = self._phases.list_phase_ids()
        phase, reachable = build_grid_phase(params, existing)
        # D2: no editor, chave sem porta não pode ser salva.
        validate_editor_key_door_pairs(phase)
        result = PhaseValidator().validate(phase)
        if not result.is_valid:
            raise ServiceError("Fase inválida: " + "; ".join(issue.message for issue in result.errors))
        if phase.phase_id in existing:
            if not _optional_bool(params, "overwrite", False):
                raise ServiceError(
                    f"A fase {phase.phase_id!r} já existe; use overwrite=true para substituí-la."
                )
            previous = self._phases.load(phase.phase_id)
            phase.revision = previous.revision + 1
            # A revisão incrementada também passa pela validação do documento final.
            result = PhaseValidator().validate(phase)
            if not result.is_valid:
                raise ServiceError("Fase inválida: " + "; ".join(issue.message for issue in result.errors))
        self._phases.save(phase)
        return {
            "phase_id": phase.phase_id, "revision": phase.revision, "saved": True,
            "entity_count": len(phase.entities), "reachable": reachable,
        }

    def _phases_test_start(self, params: dict[str, Any]) -> dict[str, Any]:
        if "draft" in params:
            draft = params.get("draft")
            if not isinstance(draft, dict):
                raise ServiceError("draft precisa ser um objeto.")
            phase, _ = build_grid_phase(draft, [])
            # D2: o mesmo contrato do editor vale no playtest do rascunho.
            validate_editor_key_door_pairs(phase)
        else:
            phase = self._phases.load(_required_str(params, "phase_id"))
        loaded = PhaseLoader().load(
            phase, spawn_individual=True, individual_id="playtest-agent",
        )
        if loaded.agent_entity_id is None:
            raise ServiceError("A fase precisa ter um ponto A para iniciar o teste.")
        objective_system = ObjectiveSystem(
            loaded.objective_graph, loaded.agent_entity_id,
            authorization=self._evaluator_authorization,
        )
        session = ManualPhaseSession(
            loaded.world,
            loaded.agent_entity_id,
            objective_system,
            scenario_system=ScenarioSystem(),
            physics_system=PhysicsSystem(
                authorization=self._evaluator_authorization
            ),
            # Módulo 29 (C4): a sessão manual guarda o snapshot inicial
            # integral para o restart — apresenta a capability do serviço.
            authorization=self._evaluator_authorization,
        )
        session_id = "playtest-" + uuid4().hex[:16]
        test = _ManualTest(
            session_id=session_id,
            phase_id=phase.phase_id,
            revision=phase.revision,
            world_width=phase.world_width,
            world_height=phase.world_height,
            agent_entity_id=loaded.agent_entity_id,
            session=session,
        )
        with self._lock:
            self._phase_tests[session_id] = test
        return self._phase_test_snapshot(test)

    def _phase_test(self, params: dict[str, Any]) -> _ManualTest:
        session_id = _required_str(params, "session_id")
        with self._lock:
            test = self._phase_tests.get(session_id)
        if test is None:
            raise ServiceError(f"Sessão de teste inexistente: {session_id!r}.")
        return test

    @staticmethod
    def _phase_test_snapshot(test: _ManualTest) -> dict[str, Any]:
        world = test.session.world
        entities = []
        for entity in world.entities:
            state = entity.components.try_get(ScenarioStateComponent)
            components = [type(component).__name__ for component in entity.components.values()]
            circle = entity.components.try_get(CircleCollider)
            rectangle = entity.components.try_get(RectangleCollider)
            entities.append({
                "entity_id": entity.entity_id,
                "entity_type": entity.entity_type,
                "x": entity.transform.position.x,
                "y": entity.transform.position.y,
                "rotation_radians": entity.transform.rotation_radians,
                "enabled": entity.enabled,
                "state": state.state.value if state is not None else None,
                "components": components,
                "radius": circle.radius if circle is not None else None,
                "width": rectangle.width if rectangle is not None else None,
                "height": rectangle.height if rectangle is not None else None,
            })
        objectives = {
            objective_id: status.value
            for objective_id, status in test.session.objectives.statuses.items()
        }
        agent = world.get_entity(test.agent_entity_id)
        return {
            "session_id": test.session_id,
            "phase_id": test.phase_id,
            "revision": test.revision,
            "world_width": test.world_width,
            "world_height": test.world_height,
            "tick": world.tick,
            "phase_state": test.session.objectives.phase_state,
            "agent_entity_id": test.agent_entity_id,
            "agent_x": agent.transform.position.x,
            "agent_y": agent.transform.position.y,
            "objectives": objectives,
            "entities": entities,
        }

    def _phases_test_move(self, params: dict[str, Any]) -> dict[str, Any]:
        test = self._phase_test(params)
        dx, dy = params.get("dx", 0.0), params.get("dy", 0.0)
        if (
            isinstance(dx, bool) or not isinstance(dx, (int, float))
            or isinstance(dy, bool) or not isinstance(dy, (int, float))
        ):
            raise ServiceError("dx e dy precisam ser números.")
        if not all(isfinite(value) for value in (dx, dy)):
            raise ServiceError("dx e dy precisam ser finitos.")
        agent = test.session.world.get_entity(test.agent_entity_id)
        position = agent.transform.position
        target = Vector2(position.x + float(dx), position.y + float(dy))
        if not (0.0 <= target.x <= test.world_width and 0.0 <= target.y <= test.world_height):
            raise ServiceError("O movimento ultrapassaria os limites do mundo.")
        test.session.move_agent(target)
        test.session.step(1)
        return self._phase_test_snapshot(test)

    def _phases_test_step(self, params: dict[str, Any]) -> dict[str, Any]:
        test = self._phase_test(params)
        count = params.get("count", 1)
        if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 500:
            raise ServiceError("count deve ser inteiro entre 1 e 500.")
        test.session.step(count)
        return self._phase_test_snapshot(test)

    def _phases_test_restart(self, params: dict[str, Any]) -> dict[str, Any]:
        test = self._phase_test(params)
        test.session.restart()
        return self._phase_test_snapshot(test)

    def _phases_test_inspect(self, params: dict[str, Any]) -> dict[str, Any]:
        test = self._phase_test(params)
        snapshot = self._phase_test_snapshot(test)
        entity_id = params.get("entity_id")
        if entity_id is not None:
            if not isinstance(entity_id, str) or not entity_id:
                raise ServiceError("entity_id inválido.")
            entity = next((item for item in snapshot["entities"] if item["entity_id"] == entity_id), None)
            if entity is None:
                raise ServiceError(f"Entidade inexistente: {entity_id!r}.")
            snapshot["selected_entity"] = entity
        return snapshot

    def _phases_test_stop(self, params: dict[str, Any]) -> dict[str, Any]:
        session_id = _required_str(params, "session_id")
        with self._lock:
            removed = self._phase_tests.pop(session_id, None)
        if removed is None:
            raise ServiceError(f"Sessão de teste inexistente: {session_id!r}.")
        return {"session_id": session_id, "stopped": True}

    def _prefabs_list(self, _params: dict[str, Any]) -> dict[str, Any]:
        return {"prefabs": self._prefabs.list()}

    def _prefabs_get(self, params: dict[str, Any]) -> dict[str, Any]:
        return self._prefabs.get(_required_str(params, "prefab_id"))

    def _prefabs_save(self, params: dict[str, Any]) -> dict[str, Any]:
        name = _required_str(params, "name")
        cols, rows = params.get("cols"), params.get("rows")
        layers, blocks = params.get("layers"), params.get("blocks")
        if (
            isinstance(cols, bool) or not isinstance(cols, int)
            or isinstance(rows, bool) or not isinstance(rows, int)
        ):
            raise ServiceError("cols e rows devem ser inteiros.")
        if not isinstance(layers, list) or not isinstance(blocks, list):
            raise ServiceError("layers e blocks devem ser listas.")
        known_layers = {
            item.get("layer_id") for item in layers
            if isinstance(item, dict) and isinstance(item.get("layer_id"), str)
        }
        try:
            parsed = [
                _block(item, index, cols, rows, known_layers)
                for index, item in enumerate(blocks)
            ]
        except (GridPhaseError, TypeError, ValueError) as exc:
            raise ServiceError(f"Bloco inválido no prefab: {exc}") from exc
        for index, block in enumerate(parsed):
            if any(_blocks_overlap(block, other) for other in parsed[index + 1:]):
                raise ServiceError("O prefab contém blocos sobrepostos.")
        teleporter_pairs: dict[str, int] = {}
        for block in blocks:
            if block.get("type") != "teleporter":
                continue
            properties = block.get("properties", {})
            if properties.get("target_entity_id"):
                raise ServiceError(
                    "Vínculos diretos de teletransportadores devem incluir o par e ser convertidos em pair_id."
                )
            pair_id = properties.get("pair_id")
            if pair_id:
                teleporter_pairs[pair_id] = teleporter_pairs.get(pair_id, 0) + 1
        if any(count != 2 for count in teleporter_pairs.values()):
            raise ServiceError("Cada pair_id de teletransportador precisa aparecer exatamente duas vezes.")
        return self._prefabs.save(
            name=name,
            cols=cols,
            rows=rows,
            layers=layers,
            blocks=blocks,
            overwrite=_optional_bool(params, "overwrite", False),
        )

    def _prefabs_delete(self, params: dict[str, Any]) -> dict[str, Any]:
        prefab_id = _required_str(params, "prefab_id")
        self._prefabs.delete(prefab_id)
        return {"prefab_id": prefab_id, "deleted": True}

    def _bundles_export(self, params: dict[str, Any]) -> dict[str, Any]:
        """Exporta um NLGBundle para ``exports/<nome>.nlgbundle`` dentro do projeto.

        A interface (Kotlin) copia o arquivo para o destino escolhido no seletor do sistema.
        """
        destination = self._managed_path("exports", _required_str(params, "file_name"), must_exist=False)
        phase_ids = _optional_str_tuple(params, "phase_ids")
        experiment_ids = _optional_str_tuple(params, "experiment_ids")
        path = PortableBundleManager().export_project(
            self.project_root,
            destination,
            phase_ids=phase_ids,
            experiment_ids=experiment_ids,
            include_project_data=_optional_bool(params, "include_project_data", True),
        )
        return {"path": str(path), "relative_path": path.relative_to(self.project_root).as_posix(),
                "size_bytes": path.stat().st_size}

    def _bundles_verify(self, params: dict[str, Any]) -> dict[str, Any]:
        source = self._managed_path("inbox", _required_str(params, "file_name"), must_exist=True)
        return PortableBundleManager().verify(source)

    def _bundles_import(self, params: dict[str, Any]) -> dict[str, Any]:
        """Importa, sem sobrescrever, um pacote colocado antes em ``inbox/``."""
        source = self._managed_path("inbox", _required_str(params, "file_name"), must_exist=True)
        written = PortableBundleManager().import_bundle(source, self.project_root)
        return {"imported": [
            Path(item).resolve().relative_to(self.project_root).as_posix() for item in written
        ]}

    def _managed_path(self, folder: str, file_name: str, *, must_exist: bool) -> Path:
        """Resolve ``<projeto>/<folder>/<file_name>`` sem permitir caminhos fora da pasta."""
        if (
            not file_name
            or file_name != Path(file_name).name
            or file_name in {".", ".."}
            or "\\" in file_name
            or file_name.startswith(".")
        ):
            raise ServiceError("file_name deve ser apenas um nome de arquivo, sem caminhos.")
        directory = self.project_root / folder
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / file_name
        if target.is_symlink():
            raise ServiceError("file_name não pode ser link simbólico.")
        if must_exist and not target.is_file():
            raise ServiceError(f"Arquivo não encontrado em {folder}/: {file_name}")
        return target

    def _experiments_list(self, _params: dict[str, Any]) -> dict[str, Any]:
        return {"experiments": list(self._experiments.list_experiments())}

    def _experiments_create(self, params: dict[str, Any]) -> dict[str, Any]:
        experiment_id = _experiment_id(params)
        if experiment_id in self._sessions:
            raise ServiceError(f"Experimento {experiment_id!r} já está ativo.")
        phase_id = _required_str(params, "phase_id")
        name = _optional_str(params, "name", experiment_id)
        notes = _optional_str(params, "notes", "")
        population_size = _optional_int(params, "population_size", 10, minimum=1)
        seed = _optional_int(params, "seed", 0)
        max_steps = _optional_int(params, "max_steps_per_episode", 10_000, minimum=1)
        # G5: cadência fixa de nascimento, configurável (padrão 5, REGRAS §8.3).
        # Só tem efeito no modo temporal (com "duration"); sem ele, o valor é
        # guardado e devolvido no status, sem uso.
        birth_interval = _optional_int(params, "birth_interval", 5, minimum=1)
        duration = ExperimentDuration.from_dict(params.get("duration"))
        phase = self._phases.load(phase_id)
        coordinator = self._build_coordinator(
            experiment_id, params.get("budget"),
            params.get("memory_retention_policy"),
            _life_policy_from_dict(params.get("life_policy")),
        )
        population = PopulationFactory().create(
            phase,
            population_size=population_size,
            seed=seed,
            experiment_id=experiment_id,
            simulation_config=SimulationConfig(seed=seed, max_steps_per_episode=max_steps),
            spatial_chat_decision=_optional_bool(params, "chat_decision", False),
        )
        coordinator.start_experiment(
            self._experiments, experiment_id, name, population, notes=notes
        )
        self._experiments.update_metadata(experiment_id, {
            "duration": duration.to_dict(),
            "birth_interval": birth_interval,
        })
        session = self._new_session(
            experiment_id, phase_id, seed, population, coordinator,
            duration=duration, temporal="duration" in params,
            birth_interval=birth_interval,
        )
        self._sessions[experiment_id] = session
        return self._describe(session)

    def _experiments_run_generation(self, params: dict[str, Any]) -> dict[str, Any]:
        session = self._session(params)
        if session.live is not None:
            raise ServiceError(
                "Há uma geração ao vivo em andamento; conclua-a ou descarte-a "
                "(experiments.live_abort) antes de usar a execução rápida."
            )
        cycle = session.coordinator.run_generation(
            session.population,
            seed=session.base_seed + session.population.generation,
        )
        session.population = cycle.next_population
        session.generations_run += 1
        session.last_cycle = _cycle_to_dict(cycle)
        description = self._describe(session)
        description["cycle"] = session.last_cycle
        return description

    def _experiments_live_step(self, params: dict[str, Any]) -> dict[str, Any]:
        """Avança a geração ao vivo ``steps`` rodadas (padrão 1) e devolve o quadro.

        A primeira chamada de cada geração a inicia (``started=true``). Quando o último
        indivíduo termina, a geração é finalizada e o quadro traz ``cycle`` e
        ``generation_finished=true``; a chamada seguinte começa a próxima geração.
        """
        session = self._session(params)
        steps = min(_optional_int(params, "steps", 1, minimum=1), MAX_LIVE_STEPS)
        started = False
        if session.live is None:
            if session.world_knowledge is None:
                raise ServiceError("Chat coletivo indisponível para este experimento.")
            live_type = TemporalLiveRun if session.temporal else LiveRun
            live_kwargs = {
                "seed": session.base_seed + session.population.generation,
            }
            if session.temporal:
                live_kwargs["duration"] = session.duration
                live_kwargs["birth_interval"] = session.birth_interval
                live_kwargs["state_path"] = str(
                    self.project_root / "runs" / session.experiment_id / "lifecycle-state.json"
                )
            session.live = live_type(
                session.coordinator, session.population, session.world_knowledge,
                **live_kwargs,
            )
            started = True
        live = session.live
        try:
            frame = live.advance(steps)
        except Exception as exc:
            session.live = None
            self._recover_population(session, exc)
            raise
        frame["started"] = started
        if live.finished and live.cycle is not None:
            cycle = live.cycle
            session.population = cycle.next_population
            session.generations_run += 1
            session.last_cycle = _cycle_to_dict(cycle)
            session.live = None
            frame["cycle"] = session.last_cycle
        elif live.finished and session.temporal:
            session.live = None
        frame["status"] = self._describe(session)
        return frame

    def _experiments_live_frame(self, params: dict[str, Any]) -> dict[str, Any]:
        """Quadro completo da geração ao vivo em andamento (para retomar a tela); ``live=false`` se não há."""
        session = self._session(params)
        if session.live is None:
            return {"live": False, "status": self._describe(session)}
        frame = session.live.snapshot()
        frame.update({"live": True, "started": False, "status": self._describe(session)})
        return frame

    def _experiments_live_abort(self, params: dict[str, Any]) -> dict[str, Any]:
        """Descarta a geração ao vivo e volta ao início dela (último checkpoint íntegro)."""
        session = self._session(params)
        if session.live is None:
            return {"experiment_id": session.experiment_id, "aborted": False}
        session.live.abort()
        session.live = None
        self._recover_population(session, None)
        return {"experiment_id": session.experiment_id, "aborted": True, **self._describe(session)}

    def _experiments_status(self, params: dict[str, Any]) -> dict[str, Any]:
        experiment_id = _experiment_id(params)
        session = self._sessions.get(experiment_id)
        if session is not None:
            return self._describe(session)
        manifest = self._experiments.read_manifest(experiment_id)
        metadata = manifest.get("metadata", {})
        return {
            "experiment_id": experiment_id,
            "active": False,
            "status": manifest.get("status", "unknown"),
            "latest_generation": manifest.get("latest_generation", 0),
            "chat_decision": bool(
                isinstance(metadata, dict) and metadata.get("chat_decision", False)
            ),
            "life_policy": metadata.get("life_policy") if isinstance(metadata, dict) else None,
            "duration": metadata.get("duration") if isinstance(metadata, dict) else None,
        }

    def _experiments_history(self, params: dict[str, Any]) -> dict[str, Any]:
        return self._experiments.history(_experiment_id(params))

    def _experiments_learning(self, params: dict[str, Any]) -> dict[str, Any]:
        """Indicadores de aprendizado entre gerações (somente leitura, sobre o que já foi gravado)."""
        experiment_id = _experiment_id(params)
        manifest = self._experiments.read_manifest(experiment_id)
        metadata = manifest.get("metadata", {})
        phase_info = metadata.get("phase", {}) if isinstance(metadata, dict) else {}
        phase_id = phase_info.get("phase_id") if isinstance(phase_info, dict) else None
        goal = None
        if phase_id:
            try:
                goal = goal_position(self._phases.load(phase_id))
            except Exception:  # fase removida ou ilegível: segue sem o progresso espacial
                goal = None
        return analyze_experiment(self._experiments, experiment_id, goal)

    # ---------------------------------------------- observabilidade (somente leitura)
    def _experiments_members(self, params: dict[str, Any]) -> dict[str, Any]:
        """Indivíduos de uma geração gravada (a última, se `generation` for omitido)."""
        generation = (
            _optional_int(params, "generation", 0, minimum=0)
            if params.get("generation") is not None else None
        )
        return observability.generation_members(
            self._experiments, _experiment_id(params), generation
        )

    def _experiments_observations(self, params: dict[str, Any]) -> dict[str, Any]:
        """Observações (sensores) de um indivíduo gravado, com janela de ticks."""
        return observability.episode_observations(
            self._experiments,
            _experiment_id(params),
            _optional_int(params, "generation", 0, minimum=0),
            _required_str(params, "member_id"),
            **_tick_window(params),
        )

    def _experiments_trajectory(self, params: dict[str, Any]) -> dict[str, Any]:
        """Caminho percorrido por um indivíduo gravado (pontos x, y por tick)."""
        window = _tick_window(params)
        window["start_tick"] = _optional_int(params, "start_tick", 0, minimum=0)
        return observability.trajectory(
            self._experiments,
            _experiment_id(params),
            _optional_int(params, "generation", 0, minimum=0),
            _required_str(params, "member_id"),
            **window,
        )

    def _experiments_neural_activity(self, params: dict[str, Any]) -> dict[str, Any]:
        """Entradas, saídas e ativações por camada de um indivíduo gravado."""
        return observability.neural_activity(
            self._experiments,
            _experiment_id(params),
            _optional_int(params, "generation", 0, minimum=0),
            _required_str(params, "member_id"),
            **_tick_window(params),
        )

    def _experiments_weight_changes(self, params: dict[str, Any]) -> dict[str, Any]:
        """Mudanças de pesos entre progenitores e descendentes (uma geração ou todas)."""
        generation = (
            _optional_int(params, "generation", 0, minimum=0)
            if params.get("generation") is not None else None
        )
        return observability.weight_changes(
            self._experiments, _experiment_id(params), generation
        )

    def _experiments_brain_diff(self, params: dict[str, Any]) -> dict[str, Any]:
        """Diferença camada a camada entre dois cérebros gravados."""
        return observability.brain_diff(
            self._experiments,
            _experiment_id(params),
            generation_a=_optional_int(params, "generation_a", 0, minimum=0),
            member_a=_required_str(params, "member_a"),
            generation_b=_optional_int(params, "generation_b", 0, minimum=0),
            member_b=_required_str(params, "member_b"),
        )

    def _experiments_provenance(self, params: dict[str, Any]) -> dict[str, Any]:
        """Parâmetros, versão do código e versão do conhecimento do experimento."""
        return observability.provenance(self._experiments, _experiment_id(params))

    def _experiments_replay_spec(self, params: dict[str, Any]) -> dict[str, Any]:
        """Seed, fase exata (id, revisão, sha256) e ações gravadas de um episódio."""
        return observability.replay_spec(
            self._experiments,
            _experiment_id(params),
            _optional_int(params, "generation", 0, minimum=0),
            _required_str(params, "member_id"),
        )

    def _experiments_compare(self, params: dict[str, Any]) -> dict[str, Any]:
        """Compara experimentos com configurações diferentes (metadata e séries históricas)."""
        ids = _optional_str_tuple(params, "experiment_ids")
        if not ids:
            raise ServiceError("experiment_ids deve listar ao menos um experimento.")
        for value in ids:
            ExperimentRepository._validate_id(value)
        return self._experiments.compare(ids)

    def _experiments_replay(self, params: dict[str, Any]) -> dict[str, Any]:
        """Reexecuta um episódio gravado pela seed e pela revisão exata da fase."""
        experiment_id = _experiment_id(params)
        generation = _optional_int(params, "generation", 0, minimum=0)
        member_id = _required_str(params, "member_id")
        spec = observability.replay_spec(self._experiments, experiment_id, generation, member_id)
        phase = self._phases.load(str(spec["phase_id"]))
        return observability.run_replay(
            self._experiments, experiment_id, generation, member_id, phase
        )

    def _experiments_report(self, params: dict[str, Any]) -> dict[str, Any]:
        """Relatório consolidado do experimento, sem episódios brutos."""
        return observability.build_report(self._experiments, _experiment_id(params))

    def _experiments_export_report(self, params: dict[str, Any]) -> dict[str, Any]:
        """Grava o relatório em ``exports/<experiment_id>-report.json`` dentro do projeto."""
        experiment_id = _experiment_id(params)
        destination = self.project_root / "exports" / f"{experiment_id}-report.json"
        path = observability.export_report(self._experiments, experiment_id, destination)
        return {"experiment_id": experiment_id, "path": str(path), "bytes": path.stat().st_size}

    def _experiments_resume(self, params: dict[str, Any]) -> dict[str, Any]:
        """Reativa um experimento persistido a partir do último ponto íntegro."""
        experiment_id = _experiment_id(params)
        if experiment_id in self._sessions:
            raise ServiceError(f"Experimento {experiment_id!r} já está ativo.")
        manifest = self._experiments.read_manifest(experiment_id)
        metadata = manifest.get("metadata", {})
        if not isinstance(metadata, dict):
            metadata = {}
        simulation = metadata.get("simulation", {})
        if not isinstance(simulation, dict):
            simulation = {}
        phase_info = metadata.get("phase", {})
        if not isinstance(phase_info, dict):
            phase_info = {}
        phase_id = _optional_str(params, "phase_id", phase_info.get("phase_id", ""))
        if not phase_id:
            raise ServiceError("phase_id ausente no manifesto e na requisição.")
        seed = _optional_int(params, "seed", simulation.get("seed", 0))
        phase = self._phases.load(phase_id)
        budget_data = params.get("budget")
        if budget_data is None:
            budget_data = metadata.get("execution_budget")
        memory_info = metadata.get("memory", {})
        if not isinstance(memory_info, dict):
            memory_info = {}
        retention_data = memory_info.get("retention_policy")
        coordinator = self._build_coordinator(
            experiment_id, budget_data, retention_data,
            _life_policy_from_dict(metadata.get("life_policy")),
        )
        lifecycle_path = self.project_root / "runs" / experiment_id / "lifecycle-state.json"
        lifecycle_state = LifecycleStateRepository(lifecycle_path).load()
        population = None
        if lifecycle_state is not None and lifecycle_state.get("population_pickle"):
            try:
                decoded = base64.b64decode(lifecycle_state["population_pickle"], validate=True)
                restored = pickle.loads(decoded)
            except Exception as exc:
                raise ServiceError(f"Estado lifecycle persistido ilegível: {exc}") from exc
            if not isinstance(restored, Population):
                raise ServiceError("Snapshot lifecycle não contém uma Population válida.")
            phase_ids = {member.episode.phase.phase_id for member in restored.members}
            if phase_ids != {phase.phase_id}:
                raise ServiceError("Snapshot lifecycle pertence a outra fase.")
            population = restored
        if population is None:
            try:
                population = coordinator.restore_interrupted_run(phase)
            except RuntimeError:
                population = self._restore_latest_checkpoint(coordinator, phase)
        # Parâmetro explícito vence o manifesto. Checkpoints antigos (cérebros sem as entradas
        # do chat) são ampliados aqui, de forma determinística, sem mudar o movimento.
        wants_chat = _optional_bool(
            params, "chat_decision", bool(metadata.get("chat_decision", False))
        )
        if wants_chat:
            enable_spatial_chat_decision(population, seed=seed)
        duration = ExperimentDuration.from_dict(metadata.get("duration"))
        saved_interval = metadata.get("birth_interval", 5)
        birth_interval = (
            saved_interval
            if isinstance(saved_interval, int) and not isinstance(saved_interval, bool)
            and saved_interval >= 1
            else 5
        )
        session = self._new_session(
            experiment_id, phase_id, seed, population, coordinator,
            duration=duration,
            temporal=isinstance(metadata.get("duration"), dict),
            birth_interval=birth_interval,
        )
        self._sessions[experiment_id] = session
        return self._describe(session)

    def _experiments_finish(self, params: dict[str, Any]) -> dict[str, Any]:
        session = self._session(params)
        status = _optional_str(params, "status", "completed")
        if session.live is not None:
            session.live.abort()
            session.live = None
        session.coordinator.finish_experiment(status=status)
        del self._sessions[session.experiment_id]
        return {"experiment_id": session.experiment_id, "status": status, "active": False}

    def _experiments_delete(self, params: dict[str, Any]) -> dict[str, Any]:
        """Exclui um experimento finalizado e seus arquivos exclusivos."""
        experiment_id = _experiment_id(params)
        if experiment_id in self._sessions:
            raise ServiceError(
                f"Finalize o experimento {experiment_id!r} antes de excluí-lo."
            )
        self._experiments.delete_experiment(experiment_id)
        # Checkpoints, diário e memória coletiva também são exclusivos deste ID.
        run_directory = self.project_root / "runs" / experiment_id
        if run_directory.exists():
            import shutil
            shutil.rmtree(run_directory)
        return {"experiment_id": experiment_id, "deleted": True}

    # ------------------------------------------------------------------ apoio
    def _build_coordinator(
        self, experiment_id: str, budget_data: Any,
        retention_data: Any = None,
        life_policy: IndividualLifePolicy | None = None,
    ) -> EvolutionCoordinator:
        # Cada experimento tem checkpoints e diário próprios em runs/<id>/, evitando
        # colisão entre ids como "generation-0001" de experimentos diferentes.
        run_root = self.project_root / "runs" / experiment_id
        run_root.mkdir(parents=True, exist_ok=True)
        return EvolutionCoordinator(
            experiment_repository=self._experiments,
            experiment_id=experiment_id,
            checkpoint_repository=FileGenerationCheckpointRepository(
                run_root, experiment_id=experiment_id
            ),
            episode_memory_repository=EpisodeMemoryRepository(
                run_root / "episode-memory.sqlite3", experiment_id=experiment_id
            ),
            recovery_journal=RunRecoveryJournal(run_root, run_id=experiment_id),
            execution_budget=_budget_from_dict(budget_data),
            memory_retention_policy=_retention_from_dict(retention_data),
            # A memória coletiva classifica descobertas (célula, item, porta…) e as pontua uma
            # vez; a repetição de ações lembradas fica desligada: cada cérebro decide sozinho.
            collective_memory=CollectiveMemory(
                run_root / "collective.sqlite3", experiment_id=experiment_id
            ),
            memory_replay_enabled=False,
            # Política de vida do núcleo: sem ela os indivíduos só terminam no limite de passos.
            life_policy=life_policy if life_policy is not None else IndividualLifePolicy(),
        )

    def _new_session(
        self, experiment_id: str, phase_id: str, seed: int,
        population: Population, coordinator: EvolutionCoordinator,
        *, duration: ExperimentDuration | None = None, temporal: bool = False,
        birth_interval: int = 5,
    ) -> _Session:
        run_root = self.project_root / "runs" / experiment_id
        run_root.mkdir(parents=True, exist_ok=True)
        world_knowledge = WorldKnowledgeMemory(
            run_root / "world-knowledge.sqlite3",
            experiment_id=experiment_id,
        )
        # Regra do chat: a mensagem dura poucas rodadas e é arquivada no depósito durável do
        # experimento antes de ser apagada. Assim a informação de quem a publicou chega ao
        # banco geral mesmo que nenhum outro indivíduo a tenha lido.
        deposit = CollectiveExperienceDeposit(
            run_root / "experience-deposit.sqlite3", experiment_id=experiment_id
        )
        world_knowledge.configure_message_lifecycle(
            ttl_rounds=DEFAULT_MESSAGE_TTL_ROUNDS,
            archiver=lambda map_id, messages: deposit.archive(map_id, messages),
        )
        return _Session(
            experiment_id, phase_id, seed, population, coordinator,
            world_knowledge=world_knowledge,
            duration=duration or ExperimentDuration(),
            temporal=temporal,
            birth_interval=birth_interval,
        )

    def _recover_population(self, session: _Session, cause: BaseException | None) -> None:
        """Volta a população ao início da geração interrompida (a metade andada não vale)."""
        phase = self._phases.load(session.phase_id)
        had_chat = any(
            member.episode.spatial_chat_decision_enabled for member in session.population.members
        )
        try:
            try:
                session.population = session.coordinator.restore_interrupted_run(phase)
            except RuntimeError:
                session.population = self._restore_latest_checkpoint(session.coordinator, phase)
            if had_chat:
                enable_spatial_chat_decision(session.population, seed=session.base_seed)
        except Exception as exc:
            motivo = f" (causa original: {cause})" if cause is not None else ""
            raise ServiceError(f"Não foi possível restaurar a geração: {exc}{motivo}") from exc

    @staticmethod
    def _restore_latest_checkpoint(coordinator: EvolutionCoordinator, phase) -> Population:
        candidates = [
            item for item in coordinator.checkpoints.list_checkpoints(
                phase_id=phase.phase_id, phase_revision=phase.revision
            )
            if item.get("valid")
        ]
        if not candidates:
            raise ServiceError("Nenhum checkpoint íntegro disponível para retomar.")
        latest = max(candidates, key=lambda item: item.get("generation", -1))
        return coordinator.restore_checkpoint(latest["checkpoint_id"], phase)

    def _session(self, params: dict[str, Any]) -> _Session:
        experiment_id = _experiment_id(params)
        session = self._sessions.get(experiment_id)
        if session is None:
            raise ServiceError(
                f"Experimento {experiment_id!r} não está ativo; use experiments.create ou experiments.resume."
            )
        return session

    @staticmethod
    def _describe(session: _Session) -> dict[str, Any]:
        summary = session.population.summary()
        return {
            "experiment_id": session.experiment_id,
            "phase_id": session.phase_id,
            "active": True,
            "generation": session.population.generation,
            "generations_run": session.generations_run,
            "live": session.live is not None,
            "chat_decision": any(
                member.episode.spatial_chat_decision_enabled
                for member in session.population.members
            ),
            "life_policy": _life_policy_to_dict(session.coordinator.life_policy),
            "duration": session.duration.to_dict(),
            "birth_interval": session.birth_interval,
            "population_size": session.population.size,
            "last_cycle": session.last_cycle,
            "population": {key: summary[key] for key in (
                "population_id", "generation", "size", "active", "completed", "failed",
                "eliminated", "timeout", "dead",
            )},
        }


def _cycle_to_dict(cycle: EvolutionCycleResult) -> dict[str, Any]:
    report = cycle.report
    return {
        "generation": report.generation,
        "population_size": report.population_size,
        "best_score": report.best_score,
        "worst_score": report.worst_score,
        "mean_score": report.mean_score,
        "completion_rate": report.completion_rate,
        "survival_rate": report.survival_rate,
        "eliminated_count": report.eliminated_count,
        "top_member_ids": list(report.top_member_ids),
        "diversity_mean_distance": report.diversity.mean_distance,
        "stagnant": bool(cycle.stagnation.is_stagnant),
        "stop_reason": cycle.execution_summary.get("stop_reason"),
        "budget_exceeded": bool(cycle.execution_summary.get("budget_exceeded", False)),
    }


def _budget_from_dict(data: Any) -> ExecutionBudget | None:
    if data is None:
        return None
    if not isinstance(data, dict):
        raise ServiceError("budget deve ser um objeto.")
    unknown = sorted(set(data) - _BUDGET_FIELDS)
    if unknown:
        raise ServiceError(f"Campos desconhecidos em budget: {unknown}.")
    return ExecutionBudget(**data)


_LIFE_POLICY_FIELDS = frozenset(item.name for item in fields(IndividualLifePolicy))


def _life_policy_to_dict(policy: IndividualLifePolicy | None) -> dict[str, int] | None:
    if policy is None:
        return None
    return {"max_steps": policy.max_steps, "minimum_score": policy.minimum_score}


def _life_policy_from_dict(data: Any) -> IndividualLifePolicy:
    """Política de vida do núcleo; ausente = padrões do núcleo (nunca uma segunda política)."""
    if data is None:
        return IndividualLifePolicy()
    if not isinstance(data, dict):
        raise ServiceError("life_policy deve ser um objeto.")
    unknown = sorted(set(data) - _LIFE_POLICY_FIELDS)
    if unknown:
        raise ServiceError(f"Campos desconhecidos em life_policy: {unknown}.")
    try:
        return IndividualLifePolicy(**data)
    except (TypeError, ValueError) as exc:
        raise ServiceError(f"life_policy inválida: {exc}") from exc


def _retention_from_dict(data: Any) -> MemoryRetentionPolicy | None:
    if data is None:
        return None
    if not isinstance(data, dict):
        raise ServiceError("memory.retention_policy deve ser um objeto.")
    values = dict(data)
    deletes_persisted = values.pop("deletes_persisted_records", False)
    if deletes_persisted is not False:
        raise ServiceError("A política de retenção não pode apagar registros persistidos.")
    allowed = frozenset(item.name for item in fields(MemoryRetentionPolicy))
    unknown = sorted(set(values) - allowed)
    if unknown:
        raise ServiceError(f"Campos desconhecidos em memory.retention_policy: {unknown}.")
    return MemoryRetentionPolicy(**values)


def _experiment_id(params: dict[str, Any]) -> str:
    value = _required_str(params, "experiment_id")
    ExperimentRepository._validate_id(value)  # impede caminhos como "../x" em runs/<id>
    return value


def _tick_window(params: dict[str, Any]) -> dict[str, Any]:
    """Janela de ticks opcional para as consultas de observabilidade."""
    end_tick = params.get("end_tick")
    if end_tick is not None:
        end_tick = _optional_int(params, "end_tick", 0, minimum=0)
    return {
        "start_tick": _optional_int(params, "start_tick", 1, minimum=0),
        "end_tick": end_tick,
        "limit": _optional_int(
            params, "limit", observability.DEFAULT_TICK_LIMIT, minimum=1
        ),
    }


def _required_str(params: dict[str, Any], key: str) -> str:
    value = params.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ServiceError(f"Parâmetro obrigatório ausente ou inválido: {key!r}.")
    return value


def _optional_str(params: dict[str, Any], key: str, default: str) -> str:
    value = params.get(key, default)
    if not isinstance(value, str):
        raise ServiceError(f"Parâmetro {key!r} deve ser texto.")
    return value


def _optional_int(
    params: dict[str, Any], key: str, default: int, *, minimum: int | None = None
) -> int:
    value = params.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ServiceError(f"Parâmetro {key!r} deve ser inteiro.")
    if minimum is not None and value < minimum:
        raise ServiceError(f"Parâmetro {key!r} deve ser >= {minimum}.")
    return value


def _optional_bool(params: dict[str, Any], key: str, default: bool) -> bool:
    value = params.get(key, default)
    if not isinstance(value, bool):
        raise ServiceError(f"Parâmetro {key!r} deve ser booleano.")
    return value


def _optional_str_tuple(params: dict[str, Any], key: str) -> tuple[str, ...] | None:
    value = params.get(key)
    if value is None:
        return None
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise ServiceError(f"Parâmetro {key!r} deve ser uma lista de textos não vazios.")
    return tuple(value)
