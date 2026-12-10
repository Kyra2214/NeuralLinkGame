"""Módulo 06 (F) — AccessClass efetiva em todos os consumidores.

Antes deste módulo, `AccessClass` era um rótulo no envelope que ninguém
aplicava: o EventBus entregava todo evento a todo assinante, e o
`ScoreTracker` guardava o payload INDIVIDUAL completo de `discovery.*`
(incluindo `metadata` com consequência/célula/estado/ação) nos seus
eventos serializáveis. A autorização agora é decidida no ponto de acesso:

1. EventBus: `subscribe(..., allowed_access=...)` declara as classes que
   o handler pode receber; sem declaração, só PUBLIC (padrão fechado).
   Evento fora das classes declaradas não é entregue — e não é falha.
2. ScoreTracker.consume: projeta o payload para campos de contabilidade
   (discovery: individual_id/discovery_id/context_id/globally_validated;
   morte: entity_id). `ScoreEvent.details` nunca carrega conteúdo
   INDIVIDUAL.
3. O exemplo A→B lia a célula de `details.metadata.consequence.cell`;
   agora lê do `discovery_id` ("spatial-cell:{x}:{y}"), que é a
   identidade da descoberta — não o conteúdo.

Já estavam efetivos antes do módulo e são apenas verificados aqui:
importação de memória coletiva rejeita outro experiment_id, e o
repositório de snapshots valida experiment_id/namespace no save e no
load. A gravação de episódios (`EpisodeRecorder`) declara todas as
classes explicitamente porque é arquivo de auditoria do operador, nunca
entregue a agentes.
"""

from neural_link_game.core.config import SimulationConfig
from neural_link_game.domain.scoring import ScoreEventKind, ScoreTracker
from neural_link_game.engine.events import (
    AccessClass, EventBus, WorldEvent, issue_evaluator_authorization,
)

# Módulo 23: estes testes exercem o bus como avaliador — assinaturas
# acima de PUBLIC e assinaturas de classe restrita pelo produtor
# apresentam a capability do avaliador.
AUTH = issue_evaluator_authorization()
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.examples.run_a_to_b_population import (
    _cell_from_discovery_id,
    _make_life,
)
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


def _event(seq, name, access_class, tick=1, **payload):
    return WorldEvent(seq, tick, name, payload, access_class=access_class)


def test_event_bus_default_is_public_only():
    bus = EventBus()
    received = []
    bus.subscribe("x", lambda event: received.append(event.name))
    bus.publish(1, "x", {}, access_class=AccessClass.PUBLIC)
    bus.publish(1, "x", {}, access_class=AccessClass.INDIVIDUAL)
    bus.publish(1, "x", {}, access_class=AccessClass.RESTRICTED)
    bus.publish(1, "x", {}, access_class=AccessClass.MISSION_SECRET,
                authorization=AUTH)
    bus.publish(1, "x", {}, access_class=AccessClass.DEBUG, authorization=AUTH)
    dispatched = bus.dispatch_pending()
    assert len(dispatched) == 5  # a fila despacha tudo; a entrega é filtrada
    assert len(received) == 1  # só o PUBLIC chega ao assinante sem declaração


def test_event_bus_declared_handler_receives_its_classes():
    bus = EventBus()
    received = []
    bus.subscribe("x", lambda event: received.append(event.access_class),
                  allowed_access={AccessClass.INDIVIDUAL, AccessClass.RESTRICTED},
                  authorization=AUTH)
    for klass in AccessClass:
        bus.publish(1, "x", {}, access_class=klass, authorization=AUTH)
    bus.dispatch_pending()
    assert set(received) == {AccessClass.INDIVIDUAL, AccessClass.RESTRICTED}


def test_event_bus_rejects_invalid_allowed_access():
    bus = EventBus()
    try:
        bus.subscribe("x", lambda event: None, allowed_access=set())
    except ValueError:
        pass
    else:
        raise AssertionError("allowed_access vazio deveria ser rejeitado")
    try:
        bus.subscribe("x", lambda event: None, allowed_access={"public"})
    except ValueError:
        pass
    else:
        raise AssertionError("allowed_access com string deveria ser rejeitado")


def test_event_bus_failed_delivery_retry_respects_authorization():
    bus = EventBus()
    calls = []
    bus.subscribe("x", lambda event: calls.append(event.name),
                  allowed_access={AccessClass.RESTRICTED}, authorization=AUTH)
    bus.publish(1, "x", {}, access_class=AccessClass.MISSION_SECRET,
                authorization=AUTH)
    bus.dispatch_pending()
    assert calls == []  # nunca entregue: não há falha para retryar
    assert bus.failures == ()


def test_score_tracker_never_stores_individual_payload():
    tracker = ScoreTracker("me")
    events = (
        _event(1, ScoreEventKind.NEW_DISCOVERY.value, AccessClass.INDIVIDUAL,
               individual_id="me", discovery_id="spatial-cell:3:7",
               context_id="ctx", globally_validated=True,
               metadata={"consequence": {"cell": {"x": 3, "y": 7}},
                         "state": [0.1], "action": [1.0]}),
        _event(2, ScoreEventKind.DEATH.value, AccessClass.RESTRICTED,
               entity_id="me", cause="danger_zone", zone_id="z9"),
    )
    # Fase B: a célula espacial vale +1 na tabela oficial (antes, +2) —
    # e a morte continua −1. O invariante do teste (nenhum payload
    # individual no score) não muda.
    assert tracker.consume(events, world=None) == 1 - 1
    discovery = tracker.events[0]
    assert discovery.details == {
        "individual_id": "me", "discovery_id": "spatial-cell:3:7",
        "context_id": "ctx", "globally_validated": True,
    }
    assert "metadata" not in discovery.details
    death = tracker.events[1]
    assert death.details == {"entity_id": "me"}
    assert "cause" not in death.details and "zone_id" not in death.details


def test_cell_from_discovery_id():
    assert _cell_from_discovery_id("spatial-cell:3:7") == (3, 7)
    assert _cell_from_discovery_id("spatial-cell:3000:2000") == (3000, 2000)
    assert _cell_from_discovery_id("door-opened:porta-1") is None
    assert _cell_from_discovery_id("spatial-cell:malformado") is None
    assert _cell_from_discovery_id("") is None


def test_real_episode_score_events_carry_no_discovery_content(tmp_path):
    """Episódio real com descobertas: nenhum evento de score guarda
    metadata, célula, consequência, estado ou ação da descoberta."""
    population_memory = PopulationMemoryManager(tmp_path / "memory")
    collective_memory = CollectiveMemory(population_memory.heritage_path, allow_unscoped=True)
    world_knowledge = WorldKnowledgeMemory(
        population_memory.heritage_path,
        chat_database_path=population_memory.chat_path,
    )
    deposit = CollectiveExperienceDeposit(
        population_memory.root / "experience-deposit.sqlite3")
    runner = _make_life(
        phase=create_single_goal_400_phase(),
        config=SimulationConfig(seed=7, max_steps_per_episode=400),
        serial=0, seed=7, collective_memory=collective_memory,
        world_knowledge=world_knowledge, semantic_memory=None,
        learning_memory=None, semantic_knowledge=None,
        population_memory=population_memory, experience_deposit=deposit,
        experiment_id="musa-module-06", penalty_regime="legacy",
    )
    for _ in range(60):
        if runner.status != "running":
            break
        runner.step((1.0, 0.0))
    discovery_events = [e for e in runner.score_tracker.events
                        if e.kind in {"discovery.new", "discovery.known"}]
    assert discovery_events, "o episódio deveria ter descoberto células"
    for event in discovery_events:
        assert "metadata" not in event.details
        assert "cell" not in event.details
        assert "consequence" not in event.details
        # Fase B: "discovery_kind" é o rótulo coarse do tipo de descoberta
        # (o mesmo que já viaja no campo do bus) — não é conteúdo: não há
        # célula, coordenada, estado, ação ou consequência nele.
        assert set(event.details) <= {
            "individual_id", "discovery_id", "discovery_kind", "context_id",
            "globally_validated",
        }
