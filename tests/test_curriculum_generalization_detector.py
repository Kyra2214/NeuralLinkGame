"""Contratos de inconclusividade e detecção do OverfittingDetector."""

from neural_link_game.curriculum.generalization import OverfittingDetector, PhaseOutcome


def _outcome(cohort: str, success: bool, member_id: str = "member-1") -> PhaseOutcome:
    return PhaseOutcome(
        member_id=member_id,
        phase_id=f"phase-{cohort}",
        cohort=cohort,
        success=success,
    )


def test_detector_is_inconclusive_without_outcomes():
    report = OverfittingDetector().evaluate(())

    assert report.overfitting_detected is None
    assert report.training_rate is None
    assert report.evaluation_rate is None
    assert report.training_evaluation_gap is None
    assert report.to_dict()["overfitting_detected"] is None


def test_detector_is_inconclusive_without_comparable_cohort():
    report = OverfittingDetector().evaluate((_outcome("training", True),))

    assert report.overfitting_detected is None
    assert report.training_rate == 1.0
    assert report.sample_counts == {"training": 1, "evaluation": 0, "novel": 0}


def test_detector_reports_no_overfitting_when_comparable_gap_is_within_threshold():
    report = OverfittingDetector(maximum_allowed_gap=0.2).evaluate(
        (
            _outcome("training", True, "a"),
            _outcome("training", True, "b"),
            _outcome("evaluation", True, "c"),
        )
    )

    assert report.training_evaluation_gap == 0.0
    assert report.overfitting_detected is False


def test_detector_reports_overfitting_when_comparable_gap_exceeds_threshold():
    report = OverfittingDetector(maximum_allowed_gap=0.2).evaluate(
        (
            _outcome("training", True, "a"),
            _outcome("evaluation", False, "b"),
        )
    )

    assert report.training_evaluation_gap == 1.0
    assert report.overfitting_detected is True
