from __future__ import annotations

import asyncio
import inspect
import traceback
from typing import Any, AsyncIterator, Sequence

from app.core.enums import Route, Sex
from app.evaluation import EvaluationHarness, Vignette
from app.llm.base import LLMError, LLMGateway, LLMMessage, ModelTier
from app.orchestration.service import ConsultationService
from app.paths.diagnosis import DiagnosisPath, Milestone
from app.persistence.database import Database
from app.persistence.store import ConsultationStore
from app.routing import LLMClassifier, Router
from app.safety.guard import SafetyGuard


# ─────────────────────────────────────────────────────────────────────────────
# Fake gateway: dispatch by keyword in the system prompt (order-independent)
# ─────────────────────────────────────────────────────────────────────────────

# Stable substrings from each component's system prompt.
CLASSIFY_KW = "router for a medical assistant"
GUARD_KW = "triage screener"
LOOP_KW = "interviewing component"
DIFFERENTIAL_KW = "refining a differential"
TEST_REC_KW = "recommend diagnostic tests"
RANKING_KW = "assess the quality of medical evidence"
MED_SAFETY_KW = "check medication safety"
WORKING_DX_KW = "produce a working diagnosis"
REPORT_KW = "write a clinical report"


def _responses(*, condition: str, confidence: float) -> dict[str, dict[str, Any]]:
    """A canned set that makes the loop converge on turn 1 and the milestone
    produce `condition` at `confidence`."""
    return {
        CLASSIFY_KW: {"route": "diagnosis"},
        GUARD_KW: {"triage_level": "routine", "red_flags": [], "advice": None},
        LOOP_KW: {
            "understanding": "case", "chief_complaint": "complaint",
            "hypotheses": [{"condition": condition, "confidence": 0.8, "supporting": [], "against": []}],
            "sufficient": True, "sufficiency_rationale": "enough", "next_question": None,
        },
        DIFFERENTIAL_KW: {
            "hypotheses": [{"condition": condition, "confidence": 0.7, "supporting": [], "against": []}],
            "summary": "s",
        },
        TEST_REC_KW: {"tests": []},
        RANKING_KW: {"appraisals": [], "overall": "none"},
        MED_SAFETY_KW: {"has_concern": False, "concerns": [], "summary": "none"},
        WORKING_DX_KW: {
            "condition": condition, "confidence": confidence,
            "risk_tier": "low", "reasoning": "r", "confirmation_pathway": "see a clinician",
        },
        REPORT_KW: {"content": "draft"},
    }



class KeywordGateway(LLMGateway):
    def __init__(self, by_keyword: dict[str, dict[str, Any]]) -> None:
        self._by_keyword = by_keyword

    async def complete_structured(
        self, *, system: str, user: str,
        history: Sequence[LLMMessage] | None = None, model: ModelTier | None = None,
    ) -> dict[str, Any]:
        for kw, resp in self._by_keyword.items():
            if kw in system:
                return resp
        raise LLMError(f"KeywordGateway: no response for prompt: {system[:40]!r}")

    async def complete_text(self, *, system, user, history=None, model=None) -> str:
        return ""

    async def stream_text(self, *, system, user, history=None, model=None) -> AsyncIterator[str]:
        yield ""


async def _harness(gateway: LLMGateway) -> tuple[EvaluationHarness, Database]:
    db = Database(":memory:")
    await db.connect()
    store = ConsultationStore(db)
    guard = SafetyGuard(gateway)
    router = Router(LLMClassifier(gateway))
    router.register(DiagnosisPath(gateway, milestone=Milestone(gateway, retrievers=[])))
    service = ConsultationService(store=store, guard=guard, router=router)
    return EvaluationHarness(service, store), db


# ─────────────────────────────────────────────────────────────────────────────
# Tests
# ─────────────────────────────────────────────────────────────────────────────

async def test_run_one_scores_a_correct_case() -> None:
    gw = KeywordGateway(_responses(condition="migraine", confidence=0.8))
    harness, db = await _harness(gw)
    try:
        v = Vignette(
            id="m1", chief_complaint="one-sided throbbing headache with nausea",
            expected_condition="migraine", age=28, sex=Sex.FEMALE,
        )
        pred = await harness.run_one(v)
        assert pred.converged is True
        assert pred.escalated is False
        assert pred.predicted_condition == "migraine"
        assert pred.confidence == 0.8
        assert pred.correct is True
    finally:
        await db.close()


async def test_run_one_scores_a_wrong_case() -> None:
    gw = KeywordGateway(_responses(condition="tension headache", confidence=0.6))
    harness, db = await _harness(gw)
    try:
        v = Vignette(
            id="m2", chief_complaint="headache",
            expected_condition="migraine",  # model will say 'tension headache'
        )
        pred = await harness.run_one(v)
        assert pred.converged is True
        assert pred.predicted_condition == "tension headache"
        assert pred.correct is False
    finally:
        await db.close()


async def test_acceptable_synonym_counts_as_correct() -> None:
    gw = KeywordGateway(_responses(condition="common cold", confidence=0.7))
    harness, db = await _harness(gw)
    try:
        v = Vignette(
            id="c1", chief_complaint="runny nose and sneezing",
            expected_condition="viral upper respiratory infection",
            acceptable=("common cold",),
        )
        pred = await harness.run_one(v)
        assert pred.correct is True, "synonym in `acceptable` should count"
    finally:
        await db.close()


async def test_run_aggregates_report() -> None:
    # Two cases at confidence 0.8: one correct, one wrong → accuracy 0.5.
    harness_correct, db1 = await _harness(
        KeywordGateway(_responses(condition="migraine", confidence=0.8))
    )
    try:
        v_ok = Vignette(id="ok", chief_complaint="headache", expected_condition="migraine")
        p_ok = await harness_correct.run_one(v_ok)
    finally:
        await db1.close()

    harness_wrong, db2 = await _harness(
        KeywordGateway(_responses(condition="tension headache", confidence=0.8))
    )
    try:
        v_bad = Vignette(id="bad", chief_complaint="headache", expected_condition="migraine")
        p_bad = await harness_wrong.run_one(v_bad)
    finally:
        await db2.close()

    from app.evaluation import build_report
    report = build_report([p_ok, p_bad])
    assert report.converged == 2
    assert abs(report.top1_accuracy - 0.5) < 1e-9
    # both at conf 0.8, half correct → that bin shows gap 0.3
    assert "Brier" in report.render()


# ─────────────────────────────────────────────────────────────────────────────
# Runner
# ─────────────────────────────────────────────────────────────────────────────

ALL_TESTS = [
    test_run_one_scores_a_correct_case,
    test_run_one_scores_a_wrong_case,
    test_acceptable_synonym_counts_as_correct,
    test_run_aggregates_report,
]


def main() -> None:
    passed = failed = 0
    for test in ALL_TESTS:
        try:
            result = test()
            if inspect.iscoroutine(result):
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
