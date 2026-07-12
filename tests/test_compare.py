"""
tests/test_compare.py
---------------------
Offline test for the comparison table renderer. Pure stdlib — runs anywhere:

    python -m tests.test_compare

The live sweep (app.evaluation.compare.main) needs OpenAI/network and isn't tested
here; this verifies the table assembly that turns per-config reports into the grid
you put in the Results chapter.
"""

from __future__ import annotations

import inspect
import traceback
from dataclasses import replace

from app.evaluation.compare import render_comparison
from app.evaluation.metrics import Prediction, build_report


def _p(vid: str, conf: float, correct: bool, latency: float) -> Prediction:
    return Prediction(
        vignette_id=vid, expected_condition="e", predicted_condition="p" if correct else "q",
        confidence=conf, correct=correct, converged=True, latency_s=latency,
    )


def test_render_comparison_table() -> None:
    # config A: 2/2 correct, fast; config B: 1/2 correct, slower
    a = build_report([_p("1", 0.9, True, 1.0), _p("2", 0.8, True, 1.0)])
    b = build_report([_p("1", 0.9, True, 3.0), _p("2", 0.9, False, 3.0)])
    table = render_comparison([("config-A", a), ("config-B", b)])

    lines = table.splitlines()
    assert lines[0].startswith("configuration")
    assert "acc" in lines[0] and "ECE" in lines[0] and "Brier" in lines[0] and "lat(s)" in lines[0]
    # both config rows present
    assert any(row.startswith("config-A") for row in lines)
    assert any(row.startswith("config-B") for row in lines)
    # config-A is perfectly accurate; config-B is 0.5
    a_row = next(r for r in lines if r.startswith("config-A"))
    b_row = next(r for r in lines if r.startswith("config-B"))
    assert "1.000" in a_row          # accuracy 1.0
    assert "0.500" in b_row          # accuracy 0.5
    assert "3.000" in b_row          # mean latency 3.0


def test_render_comparison_handles_empty_report() -> None:
    empty = build_report([])
    table = render_comparison([("empty", empty)])
    assert "empty" in table
    assert "n/a" in table  # NaN metrics render as n/a, no crash


ALL_TESTS = [
    test_render_comparison_table,
    test_render_comparison_handles_empty_report,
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
