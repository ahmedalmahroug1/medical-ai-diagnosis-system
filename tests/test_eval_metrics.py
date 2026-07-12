from __future__ import annotations

import inspect
import math
import traceback

from app.evaluation.metrics import (
    Prediction,
    brier_score,
    build_report,
    calibration_bins,
    condition_matches,
    expected_calibration_error,
    normalize,
    top1_accuracy,
)


def _p(conf: float, correct: bool, *, converged: bool = True, escalated: bool = False) -> Prediction:
    return Prediction(
        vignette_id="x", expected_condition="e",
        predicted_condition="p" if correct else "q",
        confidence=conf, correct=correct, converged=converged, escalated=escalated,
    )


def _close(a: float, b: float, tol: float = 1e-9) -> bool:
    return abs(a - b) <= tol


def test_matching_basics() -> None:
    assert normalize("  Viral Pharyngitis! ") == "viral pharyngitis"
    assert condition_matches("Viral pharyngitis", "pharyngitis")        # expected ⊂ predicted
    assert condition_matches("pharyngitis", "viral pharyngitis")        # predicted ⊂ expected
    assert condition_matches("strep throat", "tonsillitis", ("strep throat",))  # via acceptable
    assert not condition_matches("migraine", "appendicitis")
    assert not condition_matches("", "anything")


def test_ddxplus_dystonia_paraphrase_matches() -> None:
    # A clinically-correct paraphrase the model emits ("drug-induced dystonia") must
    # score as a match for "Acute dystonic reactions" via the expanded synonym table,
    # without loosening enough to accept genuinely different conditions.
    from app.evaluation.benchmarks import expected_and_acceptable
    expected = "Acute dystonic reactions"
    acc = expected_and_acceptable(expected)[1]
    assert condition_matches("Dystonia (related to antipsychotic medication)", expected, acc)
    assert condition_matches("drug-induced dystonia", expected, acc)
    # Guard against over-loosening: true near-misses must still NOT match.
    assert not condition_matches("temporomandibular joint disorder", expected, acc)
    assert not condition_matches("seizure disorder", expected, acc)


def test_perfect_calibration_is_zero_error() -> None:
    # confident+correct and unconfident+incorrect → perfectly calibrated
    preds = [_p(1.0, True), _p(1.0, True), _p(0.0, False), _p(0.0, False)]
    assert _close(brier_score(preds), 0.0)
    assert _close(expected_calibration_error(preds), 0.0)
    assert _close(top1_accuracy(preds), 0.5)


def test_overconfident_set_has_expected_error() -> None:
    # 10 predictions all at confidence 0.9, exactly half correct
    preds = [_p(0.9, True) for _ in range(5)] + [_p(0.9, False) for _ in range(5)]
    # ECE: single populated bin [0.8,1.0]: conf 0.9, acc 0.5 → gap 0.4, weight 1.0
    assert _close(expected_calibration_error(preds), 0.4)
    # Brier: (5*(0.9-1)^2 + 5*(0.9-0)^2)/10 = (0.05 + 4.05)/10 = 0.41
    assert _close(brier_score(preds), 0.41)
    assert _close(top1_accuracy(preds), 0.5)


def test_bins_place_confidences_correctly() -> None:
    preds = [_p(0.15, False), _p(0.35, True), _p(0.95, True), _p(1.0, True)]
    bins = calibration_bins(preds, n_bins=5)
    counts = [b.count for b in bins]
    # bins: [0,.2)=1, [.2,.4)=1, [.4,.6)=0, [.6,.8)=0, [.8,1.0]=2 (incl. 1.0)
    assert counts == [1, 1, 0, 0, 2], counts
    assert _close(bins[4].accuracy, 1.0)


def test_converged_and_escalated_counts() -> None:
    preds = [
        _p(0.8, True),
        _p(0.4, False),
        _p(0.0, False, converged=False, escalated=True),  # escalated, no diagnosis
        _p(0.0, False, converged=False),                  # failed to converge
    ]
    report = build_report(preds)
    assert report.n == 4
    assert report.converged == 2
    assert report.escalated == 1
    # accuracy/Brier computed only over the 2 converged
    assert _close(report.top1_accuracy, 0.5)
    assert not math.isnan(report.brier)


def test_empty_predictions_are_nan_not_crash() -> None:
    report = build_report([])
    assert report.n == 0
    assert math.isnan(report.top1_accuracy)
    assert math.isnan(report.brier)
    assert math.isnan(report.ece)
    # render must not crash on NaN/empty
    text = report.render()
    assert "n/a" in text


def test_render_contains_key_lines() -> None:
    preds = [_p(0.7, True), _p(0.3, False)]
    text = build_report(preds).render()
    assert "Brier score" in text
    assert "ECE" in text
    assert "Reliability" in text


ALL_TESTS = [
    test_matching_basics,
    test_ddxplus_dystonia_paraphrase_matches,
    test_perfect_calibration_is_zero_error,
    test_overconfident_set_has_expected_error,
    test_bins_place_confidences_correctly,
    test_converged_and_escalated_counts,
    test_empty_predictions_are_nan_not_crash,
    test_render_contains_key_lines,
]


def main() -> None:
    passed = failed = 0
    for test in ALL_TESTS:
        try:
            result = test()
            if inspect.iscoroutine(result):
                import asyncio
                asyncio.run(result)
            print(f"PASS  {test.__name__}")
            passed += 1
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAIL  {test.__name__}: {exc}")
            traceback.print_exc()
    print(f"\n{passed} passed, {failed} failed")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
