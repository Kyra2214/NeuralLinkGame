"""Testes unitários do arquivo de novidade usado no experimento A→B."""

from neural_link_game.evolution.curiosity import CuriosityArchive


def test_first_transition_is_novel_and_revisits_receive_a_smaller_signal(tmp_path):
    archive = CuriosityArchive(tmp_path / "curiosity.json")
    transition = {
        "observation": (0.1, 0.2, 0.3),
        "action": (0.5, -0.25),
        "next_observation": (0.2, 0.4, 0.6),
    }

    first = archive.observe_transition(**transition)
    second = archive.observe_transition(**transition)

    assert first.new_state is True
    assert first.new_transition is True
    assert first.intrinsic_reward == 1.0
    assert second.new_state is False
    assert second.new_transition is False
    assert 0.0 < second.intrinsic_reward < first.intrinsic_reward
    assert archive.stats() == {
        "unique_states": 1,
        "unique_transitions": 1,
        "total_transitions": 2,
    }


def test_curiosity_archive_persists_visit_counts_and_reduces_signal_after_reload(tmp_path):
    path = tmp_path / "curiosity.json"
    archive = CuriosityArchive(path)
    transition = {
        "observation": (0.1, 0.2),
        "action": (0.3, 0.4),
        "next_observation": (0.5, 0.6),
    }

    archive.observe_transition(**transition)
    archive.observe_transition(**transition)
    archive.flush()

    restored = CuriosityArchive(path)
    after_reload = restored.observe_transition(**transition)

    assert restored.stats()["total_transitions"] == 3
    assert after_reload.new_state is False
    assert after_reload.new_transition is False
    assert after_reload.intrinsic_reward < 1.0


def test_signature_limit_stops_recording_new_states_and_transitions(tmp_path):
    archive = CuriosityArchive(tmp_path / "bounded.json", max_signatures=1)

    first = archive.observe_transition(
        observation=(0.0,), action=(0.0,), next_observation=(1.0,)
    )
    second = archive.observe_transition(
        observation=(0.0,), action=(1.0,), next_observation=(2.0,)
    )

    assert first.new_state and first.new_transition
    assert second.new_state is False
    assert second.new_transition is False
    assert second.intrinsic_reward == 0.0
    assert archive.stats() == {
        "unique_states": 1,
        "unique_transitions": 1,
        "total_transitions": 2,
    }
