"""Módulo 11 — representações espaciais alternativas da célula secreta.

O filtro de herança do módulo 04 só reconhecia ``payload["cell"]`` como
dicionário ``{"x", "y"}``. O código produz a mesma célula em outros
formatos — ``block_id`` "x:y", ``knowledge_key``
"spatial-cell:<mapa>:<camada>:<x>:<y>" — e registros antigos/importados
podem trazer ``cell`` como lista/tupla ou string, ou a coordenada num
subdicionário. Todas essas representações passam a ser reconhecidas por
``_extract_cell_coordinates`` e filtradas na visão espacial.

O sanitizador unificado (módulo 01) também não via essas formas: uma
string "7:200" não casa com nenhum padrão de texto livre e ``block_id``
não estava na denylist, então ``{"block_id": "7:200"}`` atravessava
``sanitize_for_agent`` intacto. Agora valores "x:y" sob chaves de
identidade espacial são removidos, e chaves de conhecimento com
coordenadas são descartadas. Horários em texto livre ("12:30") passam
intactos: o par com dois-pontos só vale como coordenada sob uma
chave/estrutura que denota espaço.

Reparo do módulo 10 (item separado): o evento de descoberta era publicado
no bus com o ``metadata`` completo (consequence.cell), conteúdo
MISSION_SECRET que o barramento recusava ao coletor do LiveRunService.
O produtor agora publica só identidade e validação; o conteúdo completo
permanece na memória individual e na memória coletiva. O teste ao vivo
afirma a entrega restaurada sem vazamento — não linhas de "descoberta":
com a validação de duas fontes ligada, ``report_discovery`` nunca publica
``discovery.new`` (o primeiro observador recebe ``discovery.known`` e o
+2 vem por ``pending_rewards()``), então o digest, que só reage a
``discovery.new``, não produz linhas nem antes nem depois do módulo 10.
Ver o relatório do módulo 11.
"""
from __future__ import annotations

import hashlib
from dataclasses import replace
from types import SimpleNamespace

from neural_link_game.core.config import SimulationConfig
from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.engine.events import AccessClass, issue_evaluator_authorization
# Os testes atuam como avaliador: a capability é emitida aqui (módulo 23).
AUTH = issue_evaluator_authorization()

from neural_link_game.engine.episode import (
    _extract_cell_coordinates,
    _payload_cell_is_secret,
)
from neural_link_game.engine.spatial_grid import world_to_cell
from neural_link_game.examples.reference_maps import (
    create_simple_route_phase,
    create_single_goal_400_phase,
)
from neural_link_game.examples.run_a_to_b_population import _make_life
from neural_link_game.memory.access_policy import (
    classify_field,
    classify_payload,
    sanitize_for_agent,
)
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.service.core_service import CoreService

PHASE = create_single_goal_400_phase()

# Mesmo mapa e objetivo, com B a 30 unidades de A.
CLOSE_PHASE = replace(
    PHASE,
    entities=[
        PHASE.entities[0],
        replace(PHASE.entities[1], transform=Transform2D(position=Vector2(30.0, 200.0))),
    ],
)
GOAL_CELL = world_to_cell(30.0, 200.0)  # (300, 2000)
LEGIT_CELL = (100, 2000)


class _Env:
    def __init__(self, root, *, phase=CLOSE_PHASE):
        self.phase = phase
        self.population_memory = PopulationMemoryManager(root / "memory")
        self.collective_memory = CollectiveMemory(self.population_memory.heritage_path, allow_unscoped=True)
        self.world_knowledge = WorldKnowledgeMemory(
            self.population_memory.heritage_path,
            chat_database_path=self.population_memory.chat_path,
        )
        self.deposit = CollectiveExperienceDeposit(
            self.population_memory.root / "experience-deposit.sqlite3"
        )
        self.config = SimulationConfig(seed=7, max_steps_per_episode=400)

    def life(self, serial, **overrides):
        options = dict(
            phase=self.phase, config=self.config, serial=serial, seed=7,
            collective_memory=self.collective_memory, world_knowledge=self.world_knowledge,
            semantic_memory=None, learning_memory=None, semantic_knowledge=None,
            population_memory=self.population_memory, experience_deposit=self.deposit,
            experiment_id="musa-module-11",
            penalty_regime="legacy",
        )
        options.update(overrides)
        return _make_life(**options)


def _inherited(key, payload):
    return SimpleNamespace(
        kind="spatial-cell",
        knowledge_key=key,
        payload=payload,
        original_source_id="ancestor",
        evidence=(),
    )


# ---------------------------------------------------------------- extração


def test_extract_cell_coordinates_dict_baseline():
    assert _extract_cell_coordinates({"cell": {"x": 300, "y": 2000}}) == {(300, 2000)}
    assert _extract_cell_coordinates({"cell": {"x": 100, "y": 2000}}) == {(100, 2000)}
    assert _payload_cell_is_secret({"cell": {"x": 300, "y": 2000}}, frozenset({GOAL_CELL}))
    assert not _payload_cell_is_secret(
        {"cell": {"x": 100, "y": 2000}}, frozenset({GOAL_CELL})
    )


def test_extract_cell_coordinates_block_id():
    assert _extract_cell_coordinates({"block_id": "300:2000"}) == {(300, 2000)}
    assert _extract_cell_coordinates({"block_id": "100:2000"}) == {(100, 2000)}
    assert _extract_cell_coordinates({"block_id": "abc"}) == frozenset()
    assert _extract_cell_coordinates({"cell_id": "300:2000"}) == {(300, 2000)}
    assert _extract_cell_coordinates({"tile_id": "300:2000"}) == {(300, 2000)}
    secret = frozenset({GOAL_CELL})
    assert _payload_cell_is_secret({"block_id": "300:2000"}, secret)
    assert not _payload_cell_is_secret({"block_id": "100:2000"}, secret)


def test_extract_cell_coordinates_knowledge_key():
    assert _extract_cell_coordinates(
        {"knowledge_key": "spatial-cell:map:default:300:2000"}
    ) == {(300, 2000)}
    # Variante curta, sem mapa/camada.
    assert _extract_cell_coordinates({"knowledge_key": "spatial-cell:300:2000"}) == {
        (300, 2000)
    }
    # Chave de conhecimento que não é espacial não casa.
    assert _extract_cell_coordinates({"knowledge_key": "discovery:phase:foo"}) == frozenset()
    assert _extract_cell_coordinates({"knowledge_key": "transition:abc:123"}) == frozenset()
    secret = frozenset({GOAL_CELL})
    assert _payload_cell_is_secret(
        {"knowledge_key": "spatial-cell:map:default:300:2000"}, secret
    )
    assert not _payload_cell_is_secret(
        {"knowledge_key": "spatial-cell:map:default:100:2000"}, secret
    )


def test_extract_cell_coordinates_list_tuple_and_string():
    assert _extract_cell_coordinates({"cell": [300, 2000]}) == {(300, 2000)}
    assert _extract_cell_coordinates({"cell": (300, 2000)}) == {(300, 2000)}
    assert _extract_cell_coordinates({"cell": "300:2000"}) == {(300, 2000)}
    assert _extract_cell_coordinates({"cell": [100, 2000]}) == {(100, 2000)}
    assert _extract_cell_coordinates({"cell": "100:2000"}) == {(100, 2000)}
    assert _extract_cell_coordinates({"cell": "abc"}) == frozenset()
    assert _extract_cell_coordinates({"cell": [300]}) == frozenset()
    assert _extract_cell_coordinates({"cell": [300, 2000, 1]}) == frozenset()
    secret = frozenset({GOAL_CELL})
    assert _payload_cell_is_secret({"cell": [300, 2000]}, secret)
    assert _payload_cell_is_secret({"cell": "300:2000"}, secret)
    assert not _payload_cell_is_secret({"cell": [100, 2000]}, secret)
    assert not _payload_cell_is_secret({"cell": "100:2000"}, secret)


def test_extract_cell_coordinates_nested_and_bare():
    assert _extract_cell_coordinates({"data": {"block_id": "300:2000"}}) == {(300, 2000)}
    assert _extract_cell_coordinates({"outer": {"cell": {"x": 300, "y": 2000}}}) == {
        (300, 2000)
    }
    # O próprio payload pode ser a coordenada (registro importado mínimo).
    assert _extract_cell_coordinates({"x": 300, "y": 2000}) == {(300, 2000)}
    # Longitude/latitude: a ordem é (x, y) = (lon, lat), não alfabética.
    assert _extract_cell_coordinates({"lon": 300, "lat": 2000}) == {(300, 2000)}
    assert _extract_cell_coordinates({"longitude": 300, "latitude": 2000}) == {
        (300, 2000)
    }
    secret = frozenset({GOAL_CELL})
    assert _payload_cell_is_secret({"data": {"block_id": "300:2000"}}, secret)
    assert not _payload_cell_is_secret({"data": {"block_id": "100:2000"}}, secret)


def test_extract_cell_coordinates_ignores_origin_and_direction():
    # previous_cell secreta com célula legítima: o registro é legítimo.
    payload = {
        "cell": {"x": 100, "y": 2000},
        "previous_cell": {"x": 300, "y": 2000},
        "last_entry_from": {"x": 300, "y": 2000},
    }
    assert _extract_cell_coordinates(payload) == {(100, 2000)}
    assert not _payload_cell_is_secret(payload, frozenset({GOAL_CELL}))
    # (dx, dy) é direção, não posição; "entry_direction" é delta, não célula.
    assert _extract_cell_coordinates({"dx": 300, "dy": 2000}) == frozenset()
    assert _extract_cell_coordinates({"entry_direction": "1:0"}) == frozenset()
    assert _extract_cell_coordinates({"cell": {"x": True, "y": 2000}}) == frozenset()


# ------------------------------------------------------- filtro de herança


def _visible_cells(records):
    """Coordenadas de todos os registros visíveis (payload + chave)."""
    found = set()
    for record in records:
        found |= _extract_cell_coordinates(record.get("payload"))
        found |= _extract_cell_coordinates(record.get("knowledge_key", ""))
    return found


def test_inherited_block_id_and_knowledge_key_are_filtered(tmp_path):
    env = _Env(tmp_path)
    life = env.life(0)
    life.inherited_knowledge = (
        _inherited(
            "spatial-cell:map:default:100:2000",
            {"map_id": None, "block_id": "100:2000"},
        ),
        _inherited(
            "spatial-cell:map:default:300:2000",
            {"map_id": None, "block_id": "300:2000"},
        ),
        # Sem coordenada no payload: só a chave do registro aponta para B.
        _inherited("spatial-cell:map:default:300:2000", {"map_id": None}),
        # Chave de conhecimento dentro do payload (chave do registro é outra
        # célula legítima: duas heranças com a mesma chave seriam um só registro).
        _inherited(
            "spatial-cell:map:default:101:2000",
            {"map_id": None, "knowledge_key": "spatial-cell:map:default:300:2000"},
        ),
    )
    visible = life.spatial_map_knowledge
    # A célula legítima herdada passa; B não aparece em nenhum registro.
    assert any(
        record.get("payload", {}).get("block_id") == "100:2000" for record in visible
    )
    assert GOAL_CELL not in _visible_cells(visible)
    assert life.individual_map.knows(LEGIT_CELL)
    assert not life.individual_map.knows(GOAL_CELL)


def test_inherited_list_and_string_cells_are_filtered(tmp_path):
    env = _Env(tmp_path)
    life = env.life(0)
    life.inherited_knowledge = (
        _inherited("spatial-cell:map:default:100:2000", {"cell": [100, 2000]}),
        _inherited("spatial-cell:map:default:300:2000", {"cell": [300, 2000]}),
        _inherited("spatial-cell:map:default:300:2000", {"cell": "300:2000"}),
        _inherited(
            "spatial-cell:map:default:300:2000",
            {"data": {"block_id": "300:2000"}},
        ),
    )
    visible = life.spatial_map_knowledge
    assert any(
        record.get("payload", {}).get("cell") == [100, 2000] for record in visible
    )
    assert GOAL_CELL not in _visible_cells(visible)
    assert life.individual_map.knows(LEGIT_CELL)
    assert not life.individual_map.knows(GOAL_CELL)


def test_inherited_record_from_secret_cell_keeps_legit_cell(tmp_path):
    env = _Env(tmp_path)
    life = env.life(0)
    life.inherited_knowledge = (
        _inherited(
            "spatial-cell:map:default:100:2000",
            {
                "cell": {"x": 100, "y": 2000},
                "previous_cell": {"x": 300, "y": 2000},
            },
        ),
    )
    visible = life.spatial_map_knowledge
    assert any(
        record.get("payload", {}).get("cell") == {"x": 100, "y": 2000}
        for record in visible
    )
    assert life.individual_map.knows(LEGIT_CELL)


# -------------------------------------------------------------- sanitizador


def test_sanitize_removes_spatial_id_colon_pairs():
    assert sanitize_for_agent({"block_id": "7:200"}) == {}
    # Decisão documentada: o sanitizador não sabe se a célula é secreta ou
    # pública — um block_id coordenado é removido sempre.
    assert sanitize_for_agent({"block_id": "3:4"}) == {}
    assert sanitize_for_agent({"cell_id": "7:200"}) == {}
    assert sanitize_for_agent({"tile_id": "7:200"}) == {}
    assert sanitize_for_agent({"block": "7:200"}) == {}
    # Valor não coordenado sob a mesma chave sobrevive: não é coordenada.
    assert sanitize_for_agent({"block_id": "abc"}) == {"block_id": "abc"}
    assert sanitize_for_agent({"block_id": 123}) == {"block_id": 123}
    # Aninhado: só o campo espacial some.
    assert sanitize_for_agent({"outer": {"block_id": "7:200", "lesson": "ok"}}) == {
        "outer": {"lesson": "ok"}
    }
    # "cell" como string já caía pela denylist; continua caindo.
    assert sanitize_for_agent({"cell": "7:200"}) == {}


def test_sanitize_drops_spatial_knowledge_key_only():
    assert sanitize_for_agent({"knowledge_key": "spatial-cell:map:default:7:200"}) == {}
    assert sanitize_for_agent({"knowledge_key": "spatial-cell:7:200"}) == {}
    # Outras chaves de conhecimento são identificadores opacos e sobrevivem.
    assert sanitize_for_agent({"knowledge_key": "discovery:phase:foo"}) == {
        "knowledge_key": "discovery:phase:foo"
    }
    assert sanitize_for_agent({"knowledge_key": "transition:abc:123"}) == {
        "knowledge_key": "transition:abc:123"
    }
    # O campo descartado não leva o resto do payload junto.
    assert sanitize_for_agent(
        {"knowledge_key": "spatial-cell:map:default:7:200", "lesson": "ok"}
    ) == {"lesson": "ok"}


def test_sanitize_keeps_free_text_times():
    assert sanitize_for_agent({"note": "encontro às 12:30"}) == {
        "note": "encontro às 12:30"
    }
    assert sanitize_for_agent({"text": "reunião 12:30 e depois 14:00"}) == {
        "text": "reunião 12:30 e depois 14:00"
    }
    # Mas sob uma chave espacial o formato decide: "12:30" ali é coordenada.
    assert sanitize_for_agent({"block_id": "12:30"}) == {}
    # Conhecimento público válido continua intacto.
    assert sanitize_for_agent({"lesson": "a-new-cell-was-reached", "count": 3}) == {
        "lesson": "a-new-cell-was-reached",
        "count": 3,
    }


def test_classify_spatial_id_and_knowledge_key():
    assert classify_field("block_id", "7:200") is AccessClass.MISSION_SECRET
    assert classify_field("block_id", "abc") is AccessClass.PUBLIC
    assert classify_field("cell_id", "7:200") is AccessClass.MISSION_SECRET
    assert (
        classify_field("knowledge_key", "spatial-cell:map:default:7:200")
        is AccessClass.MISSION_SECRET
    )
    assert classify_field("knowledge_key", "discovery:phase:foo") is AccessClass.PUBLIC
    assert classify_payload({"block_id": "7:200"}) is AccessClass.MISSION_SECRET
    assert (
        classify_payload({"knowledge_key": "spatial-cell:map:default:7:200"})
        is AccessClass.MISSION_SECRET
    )
    assert classify_payload({"note": "encontro às 12:30"}) is AccessClass.PUBLIC


# --------------------------------------------------- reparo do módulo 10


def test_report_discovery_publishes_identity_only_on_the_bus(tmp_path):
    """O produtor projeta o evento: identidade/validação no bus, conteúdo
    completo só nas memórias. O score (+2) continua vindo do evento."""
    env = _Env(tmp_path)
    life = env.life(0)
    life.discovery_classifier = None
    life.discovery_validation_checker = None
    seen = []
    life.world.events.subscribe(
        "*", seen.append, allowed_access=frozenset(AccessClass), authorization=AUTH
    )
    life.report_discovery(
        "spatial-cell:7:200",
        is_new=True,
        context_id="module-11-context",
        metadata={
            "state": [0.0, 0.1],
            "action": [1.0, 0.0],
            "consequence": {
                "event": "spatial-cell-entered",
                "cell": {"x": 7, "y": 200},
                "previous_cell": {"x": 6, "y": 200},
                "tick": 0,
            },
        },
    )
    discoveries = [event for event in seen if event.name == "discovery.new"]
    assert len(discoveries) == 1
    # Módulo 21: o bus carrega a identidade espacial como referência opaca
    # ("discovery-ref:<digest>") + o tipo explícito — nunca a coordenada
    # em claro. O digest é estável por descoberta (sha256 do discovery_id).
    expected_ref = "discovery-ref:" + hashlib.sha256(
        b"spatial-cell:7:200"
    ).hexdigest()[:16]
    assert discoveries[0].payload == {
        "individual_id": life.agent_id,
        "discovery_id": expected_ref,
        "discovery_kind": "spatial-cell",
        "context_id": "module-11-context",
        "globally_validated": False,
    }
    assert "metadata" not in discoveries[0].payload
    assert "cell" not in discoveries[0].payload
    # O score continua: o evento projetado carrega o que o score precisa.
    # Fase B: a célula espacial vale +1 na tabela oficial (antes, +2).
    assert life.score_tracker.score == 1
    # O conteúdo completo permanece na memória individual (banco).
    records = life.individual_memory.query_local_knowledge(kind="discovery")
    assert records, "a descoberta deveria estar na memória individual"
    stored = records[0]["payload"]["metadata"]
    assert stored["consequence"]["cell"] == {"x": 7, "y": 200}
    assert stored["state"] == [0.0, 0.1]
    # O arquivo de episódio registra o evento projetado, sem o metadata.
    recorded = [
        item
        for item in life.recorder.to_dict()["events"]
        if item["name"] == "discovery.new"
    ]
    assert len(recorded) == 1
    assert "metadata" not in recorded[0]["payload"]


def test_live_generation_delivers_discovery_events_without_leak(tmp_path):
    """Geração ao vivo completa: os eventos de descoberta chegam ao coletor
    do operador (assinatura PUBLIC+INDIVIDUAL+RESTRICTED, a mesma do
    LiveRunService) sem o metadata, e o bus não registra nenhuma recusa de
    conteúdo para discovery.*. Antes do reparo, todos eram recusados."""
    service = CoreService(tmp_path / "project")
    FilePhaseRepository(service.project_root).save(create_simple_route_phase())
    phase_id = create_simple_route_phase().phase_id
    created = service.handle("experiments.create", {
        "experiment_id": "ao-vivo", "phase_id": phase_id, "population_size": 3,
        "seed": 5, "max_steps_per_episode": 60,
    })
    assert created["ok"], created

    first = service.handle("experiments.live_step", {"experiment_id": "ao-vivo", "steps": 1})
    assert first["ok"], first
    live = service._sessions["ao-vivo"].live
    assert live is not None

    # Espiões com exatamente a autorização do coletor do operador.
    operator_view = {}
    for member in live.population.members:
        seen: list = []
        member.episode.world.events.subscribe(
            "*", seen.append,
            allowed_access={
                AccessClass.PUBLIC, AccessClass.INDIVIDUAL, AccessClass.RESTRICTED,
            },
            authorization=AUTH,
        )
        operator_view[member.member_id] = seen

    finished = False
    for _ in range(200):
        reply = service.handle(
            "experiments.live_step", {"experiment_id": "ao-vivo", "steps": 5}
        )
        assert reply["ok"], reply
        if reply["result"]["generation_finished"]:
            finished = True
            break
    assert finished, "a geração deveria terminar"

    delivered = [
        event
        for seen in operator_view.values()
        for event in seen
        if event.name.startswith("discovery.")
    ]
    assert delivered, "o coletor deveria receber eventos de descoberta"
    assert all("metadata" not in event.payload for event in delivered)
    assert all("cell" not in event.payload for event in delivered)
    for member in live.population.members:
        refusals = [
            failure
            for failure in member.episode.world.events.content_refusals
            if failure.event_name.startswith("discovery.")
        ]
        assert refusals == []
