"""Módulo 31 (B-NV1): agregados/estatísticas revelam B por correlação ao
longo de um episódio?

Veredicto: REFUTADO (ver o relatório do módulo 31). A sonda
(probes-m30-38/m31_probe.py, m31_probe2.py) conduziu dois percursos
vitoriosos completos (2.981 ticks cada) e mostrou que o produtor concreto
de agregados emite só linhas neutras, que a assinatura dominante ocorre
em 299 células distintas e em 361/361 posições testadas, e que features()
ao longo do transecto A→B é plano (mean_reward 0,000). Estes testes travam
em segundos as razões estruturais dessa refutação — sem os 2×2.981 ticks
da sonda:

- discovery.new nunca dispara para células espaciais: exige is_new
  (primeira inserção) E validação independente (≥2 fontes) ao mesmo
  tempo — mutuamente exclusivos;
- as transition-evidence arquivadas somam reward 0,0 (o +2 nunca vira
  recompensa de transição);
- a assinatura semântica é função só da observação (não da posição) e
  features() é plano sem sinal;
- nenhum sensor da suíte vê B.
"""

from types import SimpleNamespace

from neural_link_game.core.coordinates import Transform2D, Vector2
from neural_link_game.domain.sensors import ProximitySensor, RaySensor
from neural_link_game.engine.entity import WorldEntity
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.experience_deposit import CollectiveExperienceDeposit
from neural_link_game.memory.semantic_memory import SemanticMemory

METADATA = {
    "state": {"sensor": [0.1, 0.2]},
    "action": {"move": [0.0, 1.0]},
    "consequence": {"event": "safe-passage"},
}


def _record(memory, individual_id, episode_id):
    return memory.classify_and_record(
        "spatial-cell:5:5",
        phase_id="phase-a",
        phase_revision=1,
        individual_id=individual_id,
        generation=0,
        episode_id=episode_id,
        tick=1,
        context_id="sector-a",
        metadata=dict(METADATA),
        validated=True,
    )


def test_discovery_new_never_fires_for_spatial_cells(tmp_path):
    """is_new = classified_as_new AND independently_validated
    (EpisodeRunner.report_discovery): a primeira fonte é nova mas não
    validada; a segunda valida mas já não é nova. A conjunção nunca vale
    — por isso discovery.new nunca dispara aqui e o +2 nunca vira
    recompensa de transição (fica só como claim pendente, módulo 02)."""
    memory = CollectiveMemory(tmp_path / "collective.sqlite3", allow_unscoped=True)
    is_new_a = _record(memory, "agent-a", "life-a")
    validated_a = memory.is_validated(
        "spatial-cell:5:5", phase_id="phase-a", phase_revision=1,
        context_id="sector-a",
    )
    assert is_new_a is True
    assert validated_a is False
    assert not (is_new_a and validated_a)

    is_new_b = _record(memory, "agent-b", "life-b")
    validated_b = memory.is_validated(
        "spatial-cell:5:5", phase_id="phase-a", phase_revision=1,
        context_id="sector-a",
    )
    assert is_new_b is False
    assert validated_b is True
    assert not (is_new_b and validated_b)


def test_transition_evidence_aggregates_carry_no_reward_signal(tmp_path):
    """O produtor concreto (transition-evidence → context_aggregates):
    30 mensagens de células diferentes com a mesma assinatura somam
    count 30 e reward_sum 0,0 — o agregado não carrega sinal de B."""
    deposit = CollectiveExperienceDeposit(tmp_path / "experience.sqlite3")
    signature = SemanticMemory(tmp_path / "semantic.sqlite3").signature(
        (0.1, 0.2, 0.0, 0.0)
    )
    messages = [
        {
            "message_id": i + 1,
            "message_type": "transition-evidence",
            "sender_id": "agent-a",
            "payload": {
                "context_signature": signature,
                "outcome": "neutral",
                "reward": 0.0,
            },
        }
        for i in range(30)
    ]
    assert deposit.archive("map-400", messages) == 30
    contexts = deposit.baseline("map-400")["contexts"]
    assert len(contexts) == 1
    assert contexts[0]["context_signature"] == signature
    assert contexts[0]["count"] == 30
    assert contexts[0]["reward_sum"] == 0.0


def test_same_observation_same_signature_anywhere(tmp_path):
    """A assinatura é o sha256 da observação arredondada a 0,1 — função só
    da observação, não da posição: a mesma observação em qualquer célula
    dá a mesma assinatura (a sonda: a assinatura dominante ocorre em 299
    células distintas e em 361/361 posições testadas)."""
    memory = SemanticMemory(tmp_path / "semantic.sqlite3")
    observation = (0.1, 0.2, 0.0, 0.0, 0.5, -0.5)
    assert memory.signature(observation) == memory.signature(observation)
    # features() sem sinal: plano ao longo de um transecto.
    for obs in [(0.1, 0.2, 0.0, 0.0), (0.3, 0.2, 0.0, 0.0), (0.9, 0.2, 0.0, 0.0)]:
        confidence, mean_reward, positive_rate = memory.features(obs)
        assert mean_reward == 0.0
        assert positive_rate == 0.0


def test_no_sensor_in_the_suite_sees_the_goal():
    """RaySensor ignora entidades 'goal' (max 6,0); ProximitySensor exclui
    a entidade-objetivo mesmo quando ela é o único candidato."""
    ray = RaySensor()
    assert ray.max_distance == 6.0
    assert "goal" in ray.ignored_entity_types

    observer = WorldEntity(
        entity_id="agent", entity_type="agent",
        transform=Transform2D(position=Vector2(0.0, 0.0)),
    )
    goal = WorldEntity(
        entity_id="goal", entity_type="goal",
        transform=Transform2D(position=Vector2(1.0, 0.0)),
    )
    world = SimpleNamespace(
        entities=[observer, goal],
        get_entity=lambda entity_id: observer,
    )
    sensor = ProximitySensor(target_types=("goal",), max_distance=8.0)
    assert sensor.nearest_target(world, "agent") is None
