"""
tests/test_patient.py
---------------------
Tests for the LLM patient simulator. Run from the project root:

    python -m tests.test_patient

Needs pydantic + aiosqlite (your env has them). The unit tests use a recording
fake gateway (no network) to check prompt construction and conversation state; the
final test drives the FULL stack with a stateful fake whose interview asks one
question before converging, proving the simulator is actually invoked and its
answer flows back into the consultation.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import traceback
from typing import Any, AsyncIterator, Sequence

from app.core.enums import Sex
from app.evaluation import EvaluationHarness, Vignette
from app.evaluation.patient import LLMPatientSimulator, llm_patient_factory
from app.llm.base import LLMError, LLMGateway, LLMMessage, ModelTier


# ─────────────────────────────────────────────────────────────────────────────
# Recording fake gateway (unit tests)
# ─────────────────────────────────────────────────────────────────────────────

class RecordingGateway(LLMGateway):
    def __init__(self, reply: str = "My head hurts on one side.", error: bool = False) -> None:
        self.calls: list[dict[str, Any]] = []
        self._reply = reply
        self._error = error

    async def complete_text(self, *, system, user, history=None, model=None) -> str:
        self.calls.append({"system": system, "user": user, "history": list(history or [])})
        if self._error:
            raise LLMError("simulated failure")
        return self._reply

    async def complete_structured(self, *, system, user, history=None, model=None) -> dict[str, Any]:
        return {}

    async def stream_text(self, *, system, user, history=None, model=None) -> AsyncIterator[str]:
        yield ""


def _vignette(**kw: Any) -> Vignette:
    base = dict(id="m", chief_complaint="headache", expected_condition="migraine")
    base.update(kw)
    return Vignette(**base)


# ─────────────────────────────────────────────────────────────────────────────
# Unit tests
# ─────────────────────────────────────────────────────────────────────────────

async def test_simulator_is_blind_to_the_diagnosis() -> None:
    gw = RecordingGateway()
    v = _vignette(
        expected_condition="migraine",
        case_description="You have a throbbing one-sided headache with nausea and light sensitivity.",
    )
    sim = LLMPatientSimulator(gw, v)
    await sim.respond(question="What brings you in today?", turn_index=0)

    system = gw.calls[0]["system"]
    assert "throbbing one-sided headache" in system           # the case is provided
    assert "migraine" not in system.lower()                   # the LABEL is not
    assert "diagnosis" in system.lower()                      # instructed not to diagnose
    assert gw.calls[0]["user"] == "What brings you in today?"


async def test_history_accumulates_with_correct_roles() -> None:
    gw = RecordingGateway(reply="It's mostly on one side.")
    sim = LLMPatientSimulator(gw, _vignette(case_description="One-sided headache."))

    await sim.respond(question="Q1", turn_index=0)
    await sim.respond(question="Q2", turn_index=1)

    assert gw.calls[0]["history"] == []          # first turn has no history
    h2 = gw.calls[1]["history"]                  # second turn sees the first exchange
    assert len(h2) == 2
    assert h2[0].role == "user" and h2[0].content == "Q1"
    assert h2[1].role == "assistant" and h2[1].content == "It's mostly on one side."
    assert gw.calls[1]["user"] == "Q2"


async def test_reply_is_cleaned() -> None:
    gw = RecordingGateway(reply='Patient: "It started two days ago."')
    sim = LLMPatientSimulator(gw, _vignette(case_description="x"))
    reply = await sim.respond(question="When did it start?", turn_index=0)
    assert reply == "It started two days ago."  # speaker label + quotes stripped


async def test_reply_is_truncated() -> None:
    gw = RecordingGateway(reply="x" * 600)
    sim = LLMPatientSimulator(gw, _vignette(case_description="x"), max_reply_chars=500)
    reply = await sim.respond(question="?", turn_index=0)
    assert len(reply) <= 501 and reply.endswith("…")


async def test_gateway_error_ends_interview() -> None:
    gw = RecordingGateway(error=True)
    sim = LLMPatientSimulator(gw, _vignette(case_description="x"))
    assert await sim.respond(question="?", turn_index=0) is None


async def test_fallback_case_when_no_description() -> None:
    gw = RecordingGateway()
    v = _vignette(
        chief_complaint="runny nose and sneezing",
        expected_condition="common cold",
        age=30, sex=Sex.FEMALE, answers=("No fever that I've measured.",),
        # no case_description
    )
    sim = LLMPatientSimulator(gw, v)
    await sim.respond(question="?", turn_index=0)

    system = gw.calls[0]["system"]
    assert "runny nose and sneezing" in system          # chief complaint folded in
    assert "30 years old" in system                     # demographics folded in
    assert "No fever that I've measured." in system     # scripted answers folded in
    assert "common cold" not in system.lower()          # still blind to the label


# ─────────────────────────────────────────────────────────────────────────────
# Integration: the simulator actually drives a multi-turn interview
# ─────────────────────────────────────────────────────────────────────────────

GUARD_KW = "triage screener"
ROUTER_KW = "router for a medical assistant"
LOOP_KW = "interviewing component"
DIFFERENTIAL_KW = "refining a differential"
TEST_REC_KW = "recommend diagnostic tests"
RANKING_KW = "assess the quality of medical evidence"
MED_SAFETY_KW = "check medication safety"
WORKING_DX_KW = "produce a working diagnosis"
REPORT_KW = "write a clinical report"


class TwoTurnGateway(LLMGateway):
    """Guard routine; the interview asks ONE question then converges; milestone
    canned; the patient (complete_text) always replies. Counts loop calls so the
    test can confirm a second turn happened (i.e. the simulator was used)."""

    def __init__(self, condition: str, confidence: float) -> None:
        self._cond = condition
        self._conf = confidence
        self.loop_calls = 0
        self.patient_calls = 0

    async def complete_structured(self, *, system, user, history=None, model=None) -> dict[str, Any]:
        if GUARD_KW in system:
            return {"triage_level": "routine", "red_flags": [], "advice": None}
        if ROUTER_KW in system:
            return {"route": "diagnosis"}
        if LOOP_KW in system:
            self.loop_calls += 1
            if self.loop_calls == 1:
                return {
                    "understanding": "early", "chief_complaint": "headache",
                    "hypotheses": [{"condition": self._cond, "confidence": 0.5, "supporting": [], "against": []}],
                    "sufficient": False, "sufficiency_rationale": "need more",
                    "next_question": "Can you tell me more about the headache?",
                }
            return {
                "understanding": "enough", "chief_complaint": "headache",
                "hypotheses": [{"condition": self._cond, "confidence": 0.8, "supporting": [], "against": []}],
                "sufficient": True, "sufficiency_rationale": "ok", "next_question": None,
            }
        if DIFFERENTIAL_KW in system:
            return {"hypotheses": [{"condition": self._cond, "confidence": 0.7, "supporting": [], "against": []}], "summary": "s"}
        if TEST_REC_KW in system:
            return {"tests": []}
        if RANKING_KW in system:
            return {"appraisals": [], "overall": "none"}
        if MED_SAFETY_KW in system:
            return {"has_concern": False, "concerns": [], "summary": "none"}
        if WORKING_DX_KW in system:
            return {"condition": self._cond, "confidence": self._conf, "risk_tier": "low",
                    "reasoning": "r", "confirmation_pathway": "see a clinician"}
        if REPORT_KW in system:
            return {"content": "draft"}
        raise LLMError(f"no structured response for {system[:30]!r}")

    async def complete_text(self, *, system, user, history=None, model=None) -> str:
        self.patient_calls += 1
        return "It's been going on for two days, mostly on one side, and it throbs."

    async def stream_text(self, *, system, user, history=None, model=None) -> AsyncIterator[str]:
        yield ""


async def test_llm_patient_drives_the_interview() -> None:
    from app.orchestration.service import ConsultationService
    from app.paths.diagnosis import DiagnosisPath, Milestone
    from app.persistence.database import Database
    from app.persistence.store import ConsultationStore
    from app.routing import LLMClassifier, Router
    from app.safety.guard import SafetyGuard

    gw = TwoTurnGateway("migraine", 0.8)
    db = Database(":memory:")
    await db.connect()
    try:
        store = ConsultationStore(db)
        guard = SafetyGuard(gw)
        router = Router(LLMClassifier(gw))
        router.register(DiagnosisPath(gw, milestone=Milestone(gw, retrievers=[])))
        service = ConsultationService(store=store, guard=guard, router=router)
        harness = EvaluationHarness(service, store, responder_factory=llm_patient_factory(gw))

        v = Vignette(
            id="m1", chief_complaint="I keep getting headaches",
            expected_condition="migraine",
            case_description="You have one-sided throbbing headaches with light sensitivity.",
        )
        pred = await harness.run_one(v)

        assert pred.converged is True
        assert pred.predicted_condition == "migraine"
        assert pred.correct is True
        assert gw.loop_calls == 2, "interview should have asked once, then converged"
        assert gw.patient_calls >= 1, "the simulator should have answered at least once"
    finally:
        await db.close()


# ─────────────────────────────────────────────────────────────────────────────
# Runner
# ─────────────────────────────────────────────────────────────────────────────

ALL_TESTS = [
    test_simulator_is_blind_to_the_diagnosis,
    test_history_accumulates_with_correct_roles,
    test_reply_is_cleaned,
    test_reply_is_truncated,
    test_gateway_error_ends_interview,
    test_fallback_case_when_no_description,
    test_llm_patient_drives_the_interview,
]


def main() -> None:
    logging.basicConfig(level=logging.WARNING)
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
