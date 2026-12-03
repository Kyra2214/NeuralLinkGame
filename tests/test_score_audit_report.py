from types import SimpleNamespace

from neural_link_game.domain.scoring import ScoreEvent
from neural_link_game.examples.run_a_to_b_population import _score_audit_report


def test_score_audit_lists_each_event_and_reconciles_final_score():
    episode = SimpleNamespace(
        agent_id="individual-000001",
        score_tracker=SimpleNamespace(
            score=1,
            events=[
                ScoreEvent(
                    kind="discovery.new",
                    tick=4,
                    delta=2,
                    details={"record_id": "discovery-1"},
                ),
                ScoreEvent(
                    kind="inactivity.penalty",
                    tick=5,
                    delta=-1,
                    details={"reason": "stationary"},
                ),
                ScoreEvent(
                    kind="discovery.known",
                    tick=6,
                    delta=0,
                    details={"record_id": "discovery-1"},
                ),
            ],
        ),
    )

    report = _score_audit_report(episode)

    assert report["individual_id"] == "individual-000001"
    assert report["event_count"] == 3
    assert report["positive_points"] == 2
    assert report["negative_points"] == -1
    assert report["score_reconstructed_from_events"] == 1
    assert report["final_score"] == 1
    assert report["unattributed_delta"] == 0
    assert report["by_kind"]["discovery.new"]["total"] == 2
    assert report["by_kind"]["inactivity.penalty"]["total"] == -1
    assert report["events"][1]["score_after_event"] == 1
    assert report["events"][1]["details"]["reason"] == "stationary"


def test_score_audit_exposes_unattributed_score_changes():
    episode = SimpleNamespace(
        agent_id="individual-000002",
        score_tracker=SimpleNamespace(
            score=7,
            events=[ScoreEvent(kind="discovery.new", tick=1, delta=2, details={})],
        ),
    )

    report = _score_audit_report(episode)

    assert report["score_reconstructed_from_events"] == 2
    assert report["final_score"] == 7
    assert report["unattributed_delta"] == 5
