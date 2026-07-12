"""
trace_rag.py
------------
Isolate the RAG contribution. Seed ONE fixed differential + transcript, then run
the milestone twice from the SAME state — once with PubMed retrieval, once without
— so the only variable is RAG. Prints the planned queries, retrieved/kept evidence,
the synthesis brief, and the working-diagnosis confidence for each.

    set OPENAI_API_KEY=...
    python trace_rag.py
"""
from __future__ import annotations

import asyncio
import copy
import logging
import sys
import textwrap

sys.path.insert(0, ".")

from app.core.enums import DiagnosticPhase, MessageRole, Route, Sex
from app.core.state import (
    ConsultationState, Hypothesis, PatientRecord, SessionState, VisitState,
)
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from app.paths.diagnosis import Milestone
from app.paths.diagnosis.pubmed import PubMedRetriever

REASONING_MODEL = "gpt-4o"
SEP = "=" * 72


def _seed_state() -> ConsultationState:
    patient = PatientRecord(patient_id="p1", age=28, sex=Sex.FEMALE)
    visit = VisitState(visit_id="v1", patient_id="p1")
    visit.chief_complaint = "one-sided throbbing headache with nausea and light sensitivity"
    visit.differential = [
        Hypothesis(condition="migraine", confidence=0.7,
                   supporting=["unilateral throbbing", "nausea", "photophobia"]),
        Hypothesis(condition="tension-type headache", confidence=0.3,
                   supporting=["recurrent headache"]),
    ]
    session = SessionState(session_id="s1", patient_id="p1", visit_id="v1",
                           active_route=Route.DIAGNOSIS, phase=DiagnosticPhase.MILESTONE)
    for role, text in [
        (MessageRole.PATIENT, "I get throbbing headaches on one side with nausea and light sensitivity."),
        (MessageRole.DOCTOR_AI, "How often do they occur and how long do they last?"),
        (MessageRole.PATIENT, "A few times a month, each lasts several hours. No aura, no weakness."),
    ]:
        session.add_message(role, text)
    return ConsultationState(patient=patient, visit=visit, session=session)


def _wrap(text: str, indent: int = 6) -> str:
    return textwrap.fill(text, width=78,
                         initial_indent=" " * indent, subsequent_indent=" " * indent)


async def _run(label: str, use_rag: bool) -> None:
    print(f"\n{SEP}\n  {label}  (RAG {'ON' if use_rag else 'OFF'})\n{SEP}")
    gateway = make_gateway(models={ModelTier.REASONING: REASONING_MODEL})
    retrievers = [PubMedRetriever()] if use_rag else []
    milestone = Milestone(gateway, retrievers=retrievers, node_timeout_s=90)
    state = _seed_state()

    await milestone.run(state)

    print("\n  [RETRIEVED / KEPT EVIDENCE]")
    if state.visit.evidence:
        for e in state.visit.evidence:
            print(f"    [{(e.quality_score or 0):.2f}] {e.identifier} {e.title}")
            if e.quality_notes:
                print(_wrap(f"finding: {e.quality_notes}"))
    else:
        print("    (none)")

    wd = state.visit.working_diagnosis
    print("\n  [WORKING DIAGNOSIS]")
    if wd:
        print(f"    {wd.condition}  —  confidence {wd.confidence:.0%}  (risk {wd.risk_tier.value})")
        print(_wrap(wd.reasoning))
    else:
        print("    (none — milestone did not converge)")


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s: %(message)s")
    await _run("RUN A", use_rag=False)
    await _run("RUN B", use_rag=True)


if __name__ == "__main__":
    asyncio.run(main())
