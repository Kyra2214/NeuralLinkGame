"""Modelos e fábrica da população inicial de indivíduos neurais."""

from dataclasses import dataclass, field
from pathlib import Path
import re
import tempfile
from typing import Any

from neural_link_game.core.config import SimulationConfig
from neural_link_game.domain.brain import NeuralNetwork, NeuralNetworkConfig
from neural_link_game.domain.phase import PhaseDocument
from neural_link_game.domain.sensors import LearnedSkillSensor, SensorSuite
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.cooperation.team import SharedObjectiveBoard
from neural_link_game.memory.learning_memory import LearningMemoryRepository


@dataclass(slots=True)
class PopulationMember:
    member_id: str
    brain_id: str
    episode: EpisodeRunner
    generation: int = 0
    # Coorte temporal (G4): no modo temporal a geração genética do substituto é
    # a do pai + 1, e a coorte em que ele nasceu vai aqui — os dois campos são
    # explícitos e nunca se confundem (a genealogia exige pai de geração
    # genética anterior; a coorte pode ser igual à do pai).
    temporal_generation: int = 0
    parent_ids: tuple[str, ...] = ()
    history: list[dict[str, Any]] = field(default_factory=list)
    episode_recorded: bool = False
    eliminated: bool = False
    role_id: str | None = None

    @property
    def brain(self) -> NeuralNetwork:
        brain = self.episode.agent.brain
        if not isinstance(brain, NeuralNetwork):
            raise TypeError("Membro da população sem NeuralNetwork conectada.")
        return brain

    def __getattr__(self, name: str) -> Any:
        # Compatibilidade de retomada: estados salvos (pickle) antes da onda 2
        # não têm ``temporal_generation``; o default é 0 em vez de AttributeError.
        if name == "temporal_generation":
            object.__setattr__(self, name, 0)
            return 0
        raise AttributeError(name)

    @property
    def status(self) -> str:
        if self.eliminated:
            return "eliminated"
        if self.episode.score_tracker.metrics.deaths > 0:
            return "dead"
        return self.episode.status


@dataclass(slots=True)
class Population:
    population_id: str
    members: list[PopulationMember]
    generation: int = 0
    # Coorte temporal mais alta já vista no modo temporal (G4). A geração
    # genética (``generation``) não avança no fluxo temporal — a coorte vive
    # aqui e no ``summary()``.
    temporal_generation: int = 0
    # Histórico leve dos membros terminados e podados (G6): registros com
    # identidade, linhagem, gerações, placar final e ticks de nascimento e
    # morte. O objeto pesado (episódio, cérebro, trajetória) é descartado na
    # poda; o registro fica para auditoria e sobrevive ao pickle/resume.
    archived_members: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.population_id.strip():
            raise ValueError("population_id não pode ser vazio.")
        if self.generation < 0:
            raise ValueError("generation não pode ser negativa.")
        if self.temporal_generation < 0:
            raise ValueError("temporal_generation não pode ser negativa.")
        if not self.members:
            raise ValueError("A população precisa conter ao menos um indivíduo.")

    def __getattr__(self, name: str) -> Any:
        # Compatibilidade de retomada: estados salvos (pickle) antes da onda 2
        # não têm ``temporal_generation`` nem ``archived_members``. O valor é
        # fixado no objeto no primeiro acesso para o ``append`` da poda não
        # se perder numa lista descartável.
        if name == "temporal_generation":
            object.__setattr__(self, name, 0)
            return 0
        if name == "archived_members":
            value: list[dict[str, Any]] = []
            object.__setattr__(self, name, value)
            return value
        raise AttributeError(name)
        member_ids = [member.member_id for member in self.members]
        brain_ids = [member.brain_id for member in self.members]
        if len(member_ids) != len(set(member_ids)):
            raise ValueError("A população contém member_id duplicado.")
        if len(brain_ids) != len(set(brain_ids)):
            raise ValueError("A população contém brain_id duplicado.")

    @property
    def size(self) -> int:
        return len(self.members)

    @property
    def active_members(self) -> tuple[PopulationMember, ...]:
        return tuple(member for member in self.members if member.status == "running")

    @property
    def completed_members(self) -> tuple[PopulationMember, ...]:
        return tuple(member for member in self.members if member.status == "success")

    @property
    def failed_members(self) -> tuple[PopulationMember, ...]:
        return tuple(member for member in self.members if member.status == "failure")

    @property
    def dead_members(self) -> tuple[PopulationMember, ...]:
        return tuple(member for member in self.members if member.status == "dead")

    def summary(self) -> dict[str, Any]:
        return {
            "population_id": self.population_id,
            "generation": self.generation,
            "temporal_generation": self.temporal_generation,
            "size": self.size,
            "archived": len(self.archived_members),
            "active": len(self.active_members),
            "completed": len(self.completed_members),
            "failed": len(self.failed_members),
            "eliminated": sum(member.eliminated for member in self.members),
            "timeout": sum(member.status == "timeout" for member in self.members),
            "dead": sum(member.episode.score_tracker.metrics.deaths > 0 for member in self.members),
            "members": [
                {
                    "member_id": member.member_id,
                    "brain_id": member.brain_id,
                    "generation": member.generation,
                    "temporal_generation": member.temporal_generation,
                    "parent_ids": list(member.parent_ids),
                    "history_count": len(member.history),
                    "status": member.status,
                    "score": member.episode.score_tracker.score,
                    "metrics": member.episode.score_tracker.metrics.to_dict(),
                }
                for member in self.members
            ],
        }


def _interface_width(interface: dict[str, Any]) -> int:
    """Largura total de uma interface (sensores + blocos extras)."""
    from neural_link_game.domain.interface_contract import InterfaceContract

    sensors = sum(
        int(InterfaceContract.from_dict(c).width)
        for c in interface.get("sensor_contracts", [])
    )
    extras = sum(int(block["width"]) for block in interface.get("extra_inputs", []))
    return sensors + extras


def enable_spatial_chat_decision(population: Population, *, seed: int = 0) -> bool:
    """Liga a decisão por chat numa população existente (ex.: retomada de checkpoint antigo).

    Cada cérebro ganha 3 entradas com peso zero e 1 saída nova ao final; as decisões
    de movimento permanecem idênticas. Idempotente: devolve ``False`` se já estava ligada.
    """
    from neural_link_game.evolution.brain_upgrade import expand_brain

    if any(member.episode.spatial_chat_decision_enabled for member in population.members):
        if not all(member.episode.spatial_chat_decision_enabled for member in population.members):
            raise ValueError("População com decisão por chat parcialmente ligada.")
        population.metadata.setdefault("neural_interface", {})["chat_decision"] = True
        return False
    if population.metadata.get("cooperative_interface"):
        raise ValueError("Decisão por chat espacial não é compatível com a interface cooperativa.")
    for index, member in enumerate(population.members):
        episode = member.episode
        old_brain = member.brain
        # A interface de origem é a atual (sem a decisão de chat); a de
        # destino é a mesma mais o bloco de 3 entradas do chat — que entra
        # ANTES do bloco de rota (sempre ligado, último). A origem é
        # identificada pelo episódio — não pelo cérebro, que pode ser legado.
        # ``expand_brain`` remapeia os pesos da rota para a nova posição.
        # Grupo C (A1, REGRAS §10.1): membro legado (sem interface) de
        # largura diferente da interface do episódio segue o mesmo ramo
        # legado de `_make_life` — expansão com carimbo do destino — em vez
        # de crashar na pré-condição do remapeamento. Um legado cuja largura
        # coincide com a origem usa o caminho conforme (remapeamento correto
        # dos pesos da rota); o defeito só existe quando a largura difere.
        source_interface = episode.observation_interface()
        episode.spatial_chat_decision_enabled = True
        target_interface = episode.observation_interface()
        sensors = episode.agent.get_component(SensorSuite)
        if old_brain.interface is None and old_brain.input_size != _interface_width(
            source_interface
        ):
            upgraded = expand_brain(
                old_brain,
                sensors.input_size + episode.extra_input_size,
                target_output_size=episode.agent.action_size + episode.extra_output_size,
                seed=seed + index + 1,
                allow_legacy_interface=True,
                stamp_interface=target_interface,
            )
        else:
            upgraded = expand_brain(
                old_brain,
                sensors.input_size + episode.extra_input_size,
                target_output_size=episode.agent.action_size + episode.extra_output_size,
                seed=seed + index + 1,
                source_interface=source_interface,
                target_interface=target_interface,
            )
        episode.attach_brain(upgraded, brain_id=member.brain_id, generation=member.generation)
    interface = dict(population.metadata.get("neural_interface") or {})
    interface["chat_decision"] = True
    population.metadata["neural_interface"] = interface
    return True


def _has_individual_learning(episode: EpisodeRunner) -> bool:
    """A fiação de aprendizagem individual já está ligada neste episódio."""
    suite = episode.agent.get_component(SensorSuite)
    return episode.stagnation_features_enabled or any(
        isinstance(sensor, LearnedSkillSensor) for sensor in suite.sensors
    )


def enable_individual_learning(
    population: Population,
    *,
    learning_memory_dir: str | Path | None = None,
    seed: int = 0,
) -> bool:
    """Liga a aprendizagem individual numa população existente (Fase C).

    Espelha ``enable_spatial_chat_decision``: cada cérebro ganha as
    entradas novas com peso zero (a decisão antiga fica idêntica até a
    mutação começar a usá-las) e a saída ``plan_mode`` sorteada; cada
    episódio ganha um repositório de aprendizagem próprio, vazio, no
    diretório dado (ou num temporário registrado nos metadados).
    Idempotente: devolve ``False`` se já estava ligada.

    Ordem com o chat: se a decisão por chat também for ligada a
    posteriori, ligue-a ANTES desta função — os blocos extras têm ordem
    fixa (chat primeiro, rota por último) e a expansão preserva as
    entradas antigas por remapeamento, mas a ordem canônica é chat
    antes da aprendizagem.
    """
    from neural_link_game.evolution.brain_upgrade import expand_brain

    if any(_has_individual_learning(member.episode) for member in population.members):
        if not all(_has_individual_learning(member.episode) for member in population.members):
            raise ValueError("População com aprendizagem individual parcialmente ligada.")
        population.metadata.setdefault("neural_interface", {})["individual_learning"] = True
        return False
    if population.metadata.get("cooperative_interface"):
        raise ValueError("Aprendizagem individual não foi validada com a interface cooperativa.")
    resolved_dir = (
        Path(learning_memory_dir).expanduser()
        if learning_memory_dir is not None
        else Path(tempfile.mkdtemp(prefix="nlg-learning-"))
    )
    resolved_dir.mkdir(parents=True, exist_ok=True)
    for index, member in enumerate(population.members):
        episode = member.episode
        old_brain = member.brain
        # A interface de origem é a atual (sem aprendizagem); a de
        # destino é a mesma mais o sensor de habilidade e os blocos
        # extras ao final. A origem é identificada pelo episódio.
        # Grupo C (A1, REGRAS §10.1): como em
        # ``enable_spatial_chat_decision``, um membro legado (sem interface)
        # de largura diferente da interface do episódio segue o ramo legado
        # (expansão com carimbo do destino); com largura igual, o caminho
        # conforme remapeia corretamente.
        source_interface = episode.observation_interface()
        learning_memory = LearningMemoryRepository(
            resolved_dir / f"{member.member_id}.sqlite3"
        )
        _wire_individual_learning(episode, learning_memory)
        target_interface = episode.observation_interface()
        sensors = episode.agent.get_component(SensorSuite)
        if old_brain.interface is None and old_brain.input_size != _interface_width(
            source_interface
        ):
            upgraded = expand_brain(
                old_brain,
                sensors.input_size + episode.extra_input_size,
                target_output_size=episode.agent.action_size + episode.extra_output_size,
                seed=seed + index + 1,
                allow_legacy_interface=True,
                stamp_interface=target_interface,
            )
        else:
            upgraded = expand_brain(
                old_brain,
                sensors.input_size + episode.extra_input_size,
                target_output_size=episode.agent.action_size + episode.extra_output_size,
                seed=seed + index + 1,
                source_interface=source_interface,
                target_interface=target_interface,
            )
        episode.attach_brain(upgraded, brain_id=member.brain_id, generation=member.generation)
    interface = dict(population.metadata.get("neural_interface") or {})
    interface["individual_learning"] = True
    population.metadata["neural_interface"] = interface
    population.metadata["learning_memory_dir"] = str(resolved_dir)
    return True


def _wire_individual_learning(
    episode: EpisodeRunner, learning_memory: LearningMemoryRepository,
) -> int:
    """Liga a aprendizagem individual a um episódio ainda sem cérebro.

    Fase C (missão pós-forense 12×12): o canal conhecimento→decisão é
    CONTEXTO, nunca substituição — o cérebro continua responsável pela
    decisão; a memória só alimenta entradas neurais:

    - sensor de mapa individual (20 entradas, só o mapa da própria vida —
      a célula de B nunca é registrada nele, módulo 04);
    - ``LearnedSkillSensor`` (3 entradas: confiança e ação sugerida da
      habilidade validada mais forte — o cérebro pode ignorá-la);
    - features de estagnação (4 entradas: tempo na célula, passos sem
      progresso, colisões seguidas, binário de progresso);
    - planejamento contextual (D9: saída ``plan_mode`` + penalidade de
      -1 por repetição improdutiva comprovada, REGRAS §2.3).

    O repositório é POR VIDA: registra só a experiência deste indivíduo.
    O que vem de outros indivíduos chega por herança (Fase D) como
    contexto em memória — ``_inherited_skills`` —, nunca como linha do
    banco nem como experiência pessoal: os contribuidores continuam
    sendo os ancestrais, e ``validated_skill_count`` não as conta.
    O contexto de aprendizagem é só os sensores-base (``semantic_memory_
    base_size``): a observação gravada nunca inclui as features de
    memória (circularidade) nem coordenadas — todos os valores dos
    sensores vivem em [-1, 1], de modo que nenhuma coordenada de mundo
    pode entrar no banco (revisão de segredo, Fase C).

    Devolve o tamanho-base dos sensores. As flags mudam a interface de
    observação: num episódio sem cérebro, o cérebro criado depois já
    nasce com a interface certa; num episódio com cérebro (retrofit via
    ``enable_individual_learning``), o chamador precisa expandir e
    re-anexar o cérebro antes do próximo observe/decide — a verificação
    de interface em ``_compute_observation`` falha alto se isso não for
    feito.
    """
    suite = episode.agent.get_component(SensorSuite)
    base_sensors = tuple(
        sensor for sensor in suite.sensors
        if not isinstance(sensor, LearnedSkillSensor)
    )
    base_size = sum(sensor.descriptor.output_size for sensor in base_sensors)
    episode.individual_map_sensor_enabled = True
    episode.stagnation_features_enabled = True
    episode.contextual_planning_enabled = True
    suite.sensors = base_sensors + (
        LearnedSkillSensor(learning_memory, base_sensors),
    )
    episode.learning_memory = learning_memory
    episode.semantic_memory_base_size = base_size
    return base_size


class PopulationFactory:
    REFERENCE_SIZE = 10

    def create(
        self,
        phase: PhaseDocument,
        *,
        population_size: int = REFERENCE_SIZE,
        seed: int = 0,
        population_id: str | None = None,
        experiment_id: str | None = None,
        simulation_config: SimulationConfig | None = None,
        brain_config: NeuralNetworkConfig | None = None,
        generation: int = 0,
        cooperative_message_payload_size: int = 0,
        cooperative_max_messages: int = 4,
        shared_objective_board: SharedObjectiveBoard | None = None,
        cooperative_role_vocabulary: tuple[str, ...] = (),
        cooperative_role_ids: tuple[str, ...] = (),
        spatial_chat_decision: bool = False,
        # Fase C: aprendizagem individual durante a vida (mapa + habilidade
        # validada + estagnação como contexto, D9). Opt-in: ligar muda a
        # interface do cérebro (24 -> 63 entradas com aprendizagem, 66 com
        # a decisão por chat — o planejamento de rota, sempre ligado desde
        # 2026-12-11, soma 12 entradas; 2 -> 3 saídas com aprendizagem, 4
        # com chat) e por isso não é o padrão — cérebros e checkpoints
        # existentes mantêm a interface histórica. Um runner liga com uma flag.
        individual_learning: bool = False,
        # Mapa navegável + planejamento próprio de rota (mudança de desenho
        # 2026-12-10; parte PERMANENTE da interface por decisão de
        # Alexandre 2026-12-11 — não existe flag nem opção de desligar):
        # +12 entradas ao final (8 de marcos com identidade + 4 da rota
        # proposta), nenhuma saída nova. A rota lê o mapa navegável do
        # episódio (que existe sempre), não o sensor de mapa da
        # aprendizagem individual — por isso NÃO exige
        # ``individual_learning``.
        learning_memory_dir: str | Path | None = None,
        # Fase 1 (chat dos vivos): memória de conhecimento do mundo
        # (``WorldKnowledgeMemory``) compartilhada pela população — o chat
        # semântico durante a vida. Opt-in como as demais flags: sem ela,
        # ``world_knowledge_memory`` continua ``None`` e nenhuma mensagem
        # é publicada nem ingerida durante a vida (o defeito do re-run
        # 12×12 com flags ligadas). Quando fornecida, a comunicação
        # coletiva é ligada em modo contínuo em todos os membros.
        world_knowledge_memory: Any | None = None,
    ) -> Population:
        if not isinstance(spatial_chat_decision, bool):
            raise ValueError("spatial_chat_decision deve ser booleano.")
        if not isinstance(individual_learning, bool):
            raise ValueError("individual_learning deve ser booleano.")
        if learning_memory_dir is not None and not isinstance(
            learning_memory_dir, (str, Path)
        ):
            raise TypeError("learning_memory_dir deve ser caminho ou None.")
        if experiment_id is not None and (not isinstance(experiment_id, str) or not experiment_id.strip()):
            raise ValueError("experiment_id deve ser texto não vazio ou None.")
        if spatial_chat_decision and (cooperative_message_payload_size or cooperative_role_vocabulary):
            raise ValueError(
                "A decisão por chat espacial ainda não é compatível com a interface cooperativa."
            )
        if (
            isinstance(population_size, bool)
            or not isinstance(population_size, int)
            or population_size < 1
        ):
            raise ValueError("population_size deve ser um inteiro positivo.")
        if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
            raise ValueError("generation deve ser um inteiro não negativo.")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed deve ser inteiro.")
        identifier = population_id or f"population-{seed}"
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", identifier):
            raise ValueError("population_id deve conter 1 a 40 caracteres alfanuméricos, '_' ou '-'.")
        if (
            isinstance(cooperative_message_payload_size, bool)
            or not isinstance(cooperative_message_payload_size, int)
            or cooperative_message_payload_size < 0
        ):
            raise ValueError("cooperative_message_payload_size deve ser inteiro não negativo.")
        if (
            isinstance(cooperative_max_messages, bool)
            or not isinstance(cooperative_max_messages, int)
            or cooperative_max_messages < 1
        ):
            raise ValueError("cooperative_max_messages deve ser inteiro positivo.")
        if len(cooperative_role_vocabulary) != len(set(cooperative_role_vocabulary)):
            raise ValueError("cooperative_role_vocabulary contém duplicatas.")
        if any(not role.strip() for role in cooperative_role_vocabulary):
            raise ValueError("cooperative_role_vocabulary contém papel vazio.")
        if cooperative_role_vocabulary:
            if len(cooperative_role_ids) != population_size:
                raise ValueError("É necessário atribuir um papel a cada membro.")
            if any(role not in cooperative_role_vocabulary for role in cooperative_role_ids):
                raise ValueError("cooperative_role_ids contém papel fora do vocabulário.")
        elif cooperative_role_ids:
            raise ValueError("cooperative_role_ids exige cooperative_role_vocabulary.")
        config = simulation_config or SimulationConfig(seed=seed)
        members: list[PopulationMember] = []
        resolved_brain_config = brain_config
        # Fase C: um repositório de aprendizagem por vida, num diretório só
        # da população. Sem diretório explícito, um temporário é criado e
        # registrado nos metadados — a limpeza é do chamador (a
        # persistência é tema da Fase F; por ora o diretório é descartável
        # como o de memória coletiva dos experimentos).
        resolved_learning_dir: Path | None = None
        if individual_learning:
            resolved_learning_dir = (
                Path(learning_memory_dir).expanduser()
                if learning_memory_dir is not None
                else Path(tempfile.mkdtemp(prefix="nlg-learning-"))
            )
            resolved_learning_dir.mkdir(parents=True, exist_ok=True)

        for index in range(population_size):
            member_id = f"{identifier}-individual-{index:03d}"
            brain_id = f"{identifier}-brain-{index:03d}"
            episode = EpisodeRunner(
                phase,
                config,
                individual_id=member_id,
                experiment_id=experiment_id,
                shared_objective_board=shared_objective_board,
            )
            if episode.agent_id != member_id:
                raise ValueError(
                    f"Não foi possível reservar a identidade {member_id!r} para o indivíduo."
                )
            # Decisão do chat: +3 entradas e +1 saída, sempre ao final (ver EpisodeRunner.extra_*).
            episode.spatial_chat_decision_enabled = spatial_chat_decision
            if world_knowledge_memory is not None:
                # Fase 1 (chat dos vivos): sem esta fiação o chat semântico
                # nunca é publicado nem ingerido durante a vida, mesmo com
                # spatial_chat_decision ligado — o defeito do re-run 12×12.
                episode.world_knowledge_memory = world_knowledge_memory
                episode.collective_communication_enabled = True
            if individual_learning:
                assert resolved_learning_dir is not None
                learning_memory = LearningMemoryRepository(
                    resolved_learning_dir / f"{member_id}.sqlite3"
                )
                _wire_individual_learning(episode, learning_memory)
            sensor_suite = episode.agent.get_component(SensorSuite)
            if resolved_brain_config is None:
                resolved_brain_config = NeuralNetworkConfig(
                    input_size=sensor_suite.input_size + (
                        cooperative_max_messages * (1 + cooperative_message_payload_size)
                        if cooperative_message_payload_size else 0
                    ) + len(cooperative_role_vocabulary) + episode.extra_input_size,
                    hidden_layers=(16, 12),
                    output_size=(
                        episode.agent.action_size + cooperative_message_payload_size
                        + episode.extra_output_size
                    ),
                )
            expected_input_size = sensor_suite.input_size + (
                cooperative_max_messages * (1 + cooperative_message_payload_size)
                if cooperative_message_payload_size else 0
            ) + len(cooperative_role_vocabulary) + episode.extra_input_size
            expected_output_size = (
                episode.agent.action_size + cooperative_message_payload_size
                + episode.extra_output_size
            )
            episode.cooperative_input_size = expected_input_size - (
                sensor_suite.input_size + episode.extra_input_size
            )
            episode.cooperative_output_size = (
                expected_output_size - (episode.agent.action_size + episode.extra_output_size)
            )
            if resolved_brain_config.input_size != expected_input_size:
                raise ValueError(
                    f"Configuração neural espera {resolved_brain_config.input_size} entradas, "
                    f"mas a interface cooperativa exige {expected_input_size}."
                )
            if resolved_brain_config.output_size != expected_output_size:
                raise ValueError(
                    f"A interface {episode.agent.action_schema} exige "
                    f"{expected_output_size} saídas (ação + comunicação)."
                )
            brain = NeuralNetwork(
                resolved_brain_config, seed=seed + index,
                interface=episode.observation_interface(),
            )
            episode.attach_brain(
                brain,
                brain_id=brain_id,
                generation=generation,
            )
            members.append(
                PopulationMember(
                    member_id=member_id,
                    brain_id=brain_id,
                    episode=episode,
                    generation=generation,
                    role_id=(
                        cooperative_role_ids[index]
                        if cooperative_role_vocabulary else None
                    ),
                )
            )

        return Population(
            population_id=identifier,
            members=members,
            generation=generation,
            metadata={
                "seed": seed,
                "experiment_id": experiment_id,
                "phase_id": phase.phase_id,
                "phase_revision": phase.revision,
                "simulation_seed": config.seed,
                "brain_seeds": [seed + index for index in range(population_size)],
                "reference_size": self.REFERENCE_SIZE,
                "body_profile": episode.agent.body_profile.to_dict(),
                "neural_interface": {
                    "input_size": sensor_suite.input_size,
                    "output_size": episode.agent.action_size,
                    "action_schema": episode.agent.action_schema,
                    "chat_decision": spatial_chat_decision,
                    "individual_learning": individual_learning,
                    "world_knowledge_chat": world_knowledge_memory is not None,
                    "route_planning": True,
                },
                "learning_memory_dir": (
                    str(resolved_learning_dir)
                    if resolved_learning_dir is not None else None
                ),
                "shared_objectives": (
                    list(shared_objective_board.objectives)
                    if shared_objective_board is not None else None
                ),
                "cooperative_interface": (
                    {
                        "message_payload_size": cooperative_message_payload_size,
                        "max_messages": (
                            cooperative_max_messages if cooperative_message_payload_size else 0
                        ),
                        "role_vocabulary": list(cooperative_role_vocabulary),
                        "input_size": resolved_brain_config.input_size,
                        "output_size": resolved_brain_config.output_size,
                    }
                    if cooperative_message_payload_size or cooperative_role_vocabulary else None
                ),
                "role_assignments": (
                    {
                        member.member_id: member.role_id
                        for member in members
                        if member.role_id is not None
                    }
                    if cooperative_role_vocabulary else {}
                ),
            },
        )
