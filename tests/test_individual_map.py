"""Testes do mapa individual e do sensor de mapa (D6)."""
import pytest

from neural_link_game.core.config import SimulationConfig
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.engine.individual_map import MAP_FEATURE_COUNT, IndividualSpatialMap
from neural_link_game.examples.reference_maps import create_single_goal_400_phase


def test_features_have_fixed_size_and_range():
    spatial = IndividualSpatialMap(20.0, 20.0)
    spatial.record_visit((5, 5))
    values = spatial.features(5.5, 5.5)
    assert len(values) == MAP_FEATURE_COUNT == 20
    assert all(0.0 <= value <= 1.0 for value in values)


def test_extent_counts_contiguous_known_cells_per_direction():
    spatial = IndividualSpatialMap(20.0, 20.0, extent_limit=8)
    spatial.record_visit((5, 5))
    spatial.add_known_many([(6, 5), (7, 5), (8, 5), (5, 7)])
    values = spatial.features(5.5, 5.5)
    east, north = values[2], values[4]
    # Módulo 26 (E3): as extensões chegam ao cérebro quantizadas em 4
    # níveis — 3/8 (0,375) lê-se 1/3; a contagem bruta continua em
    # _direction_extents.
    assert east == pytest.approx(1 / 3)
    assert north == 0.0  # (5, 6) é desconhecida; (5, 7) não é contígua


def test_visits_only_count_own_entries_and_saturate():
    spatial = IndividualSpatialMap(10.0, 10.0)
    spatial.add_known((1, 1))
    assert spatial.visits((1, 1)) == 0
    for _ in range(25):
        spatial.record_visit((1, 1))
    assert spatial.features(1.5, 1.5)[18] == 1.0


def test_map_size_feature_grows_with_known_cells():
    spatial = IndividualSpatialMap(10.0, 10.0)
    before = spatial.features(0.5, 0.5)[19]
    spatial.add_known_many([(x, 0) for x in range(1, 6)])
    assert spatial.features(0.5, 0.5)[19] > before


def test_invalid_dimensions_are_rejected():
    with pytest.raises(ValueError):
        IndividualSpatialMap(0.0, 10.0)


def _runner(sensor: bool) -> EpisodeRunner:
    runner = EpisodeRunner(create_single_goal_400_phase(), SimulationConfig())
    runner.individual_map_sensor_enabled = sensor
    return runner


def test_observation_size_follows_extra_input_size():
    base = len(_runner(False).observe())
    runner = _runner(True)
    assert runner.extra_input_size == 32  # 20 do mapa + 12 da rota (sempre ligada)
    assert len(runner.observe()) == base + 20


def test_sensor_disabled_keeps_only_route_block():
    # Sem o sensor de mapa, só resta o bloco de rota (sempre ligado).
    assert _runner(False).extra_input_size == 12


def test_own_visit_updates_map_without_sql():
    runner = _runner(True)
    runner._record_spatial_visit((2, 2), (3, 2))
    assert runner.individual_map.knows((3, 2))
    assert runner.individual_map.visits((3, 2)) == 1


def test_reset_preserves_individual_map_and_flag():
    runner = _runner(True)
    runner._record_spatial_visit((2, 2), (3, 2))
    runner.reset()
    assert runner.individual_map_sensor_enabled
    assert runner.individual_map.knows((3, 2))


# ---- D7: decisão enriquecida sobre ofertas espaciais -------------------------------------------
def _offer(message_id: int, x: int, y: int, tick: int = 0) -> dict:
    return {
        "message_id": message_id, "sender_id": "outro", "generation": 0, "episode_id": "e",
        "tick": tick, "message_type": "area-discovery", "payload": {"area": {"x": x, "y": y}},
    }


def _chat_runner(enriched: bool) -> EpisodeRunner:
    runner = EpisodeRunner(create_single_goal_400_phase(), SimulationConfig())
    runner.spatial_chat_decision_enabled = True
    runner.spatial_chat_enriched_enabled = enriched
    return runner


def test_enriched_offer_adds_five_inputs_at_the_end():
    plain, enriched = _chat_runner(False), _chat_runner(True)
    assert enriched.extra_input_size == plain.extra_input_size + 5
    assert len(enriched.observe()) == len(plain.observe()) + 5


def test_offer_context_uses_only_individual_map():
    runner = _chat_runner(True)
    # A oferta carrega a célula SEMÂNTICA (4, 4); o contexto usa o
    # centro semântico (4.5, 4.5) e as vizinhas semânticas (H-G1).
    runner._pending_collective_map_messages[7] = _offer(7, 4, 4)
    runner.observe()
    distance, known, unknown, age, pending = runner._spatial_offer_context_features()
    assert known == 0.0 and unknown == 1.0 and pending == pytest.approx(1 / 5)
    position = runner.agent.transform.position
    assert distance == pytest.approx(
        ((4.5 - position.x) ** 2 + (4.5 - position.y) ** 2) ** 0.5
        / (400.0**2 + 400.0**2) ** 0.5
    )
    # Conhecer a célula semântica é conhecer alguma das suas
    # minicélulas: (44, 44) é minicélula de (4, 4); a minicélula
    # (4, 4) seria da célula semântica (0, 0) — o erro antigo.
    runner.individual_map.add_known((44, 44))
    assert runner._spatial_offer_context_features()[1] == 1.0
    assert 0.0 <= distance <= 1.0 and age == 0.0


def test_choice_applies_to_the_offer_in_view():
    runner = _chat_runner(True)
    runner.individual_memory = None
    runner._pending_collective_map_messages[1] = _offer(1, 3, 3)
    runner.observe()  # oferta 1 em vista
    runner._pending_collective_map_messages[0] = _offer(0, 9, 9)  # chega depois, id menor
    runner._resolve_spatial_chat_choice(
        -1.0, decision_id=f"{runner.episode_id}:decision:1"
    )  # ignorar
    assert 1 not in runner._pending_collective_map_messages
    assert 0 in runner._pending_collective_map_messages
    runner.world.events.dispatch_pending()
    event = next(
        item for item in runner.recorder.to_dict()["events"]
        if item["name"] == "collective_map_message.ignored"
    )
    assert event["actor_id"] == runner.agent_id
    assert event["decision_id"] == f"{runner.episode_id}:decision:1"
    assert event["action_id"].startswith(f"{runner.episode_id}:action:")
    assert event["consequence"] == {"message_status": "ignored", "message_id": 1}
    assert event["provenance"] == ["neural-output"]


def test_reset_preserves_enriched_flag():
    runner = _chat_runner(True)
    runner.reset()
    assert runner.spatial_chat_enriched_enabled and runner.spatial_chat_decision_enabled
