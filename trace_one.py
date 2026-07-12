"""
trace_one.py
------------
Run ONE vignette with full verbose output:
  - every system question + patient answer printed in real time
  - milestone node results printed after convergence
  - run twice: RAG OFF then RAG ON
  - safety guard always OFF

Usage:
    set OPENAI_API_KEY=sk-...
    set ENABLE_SAFETY_GUARD=false
    python trace_one.py
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
import textwrap

sys.path.insert(0, ".")

from app.config import settings
from app.core.enums import DiagnosticPhase
from app.evaluation.compare import EvalConfig, _build_service
from app.evaluation.patient import llm_patient_factory
from app.evaluation.vignettes import SAMPLE_VIGNETTES, Vignette
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from app.persistence.database import Database
from app.persistence.store import ConsultationStore

# ── Pick the vignette to trace ───────────────────────────────────────────────
VIGNETTE: Vignette = next(v for v in SAMPLE_VIGNETTES if v.id == "migraine-01")

REASONING_MODEL = "gpt-4o"
PATIENT_MODEL   = "gpt-4o-mini"

SEP  = "-" * 72
SEP2 = "=" * 72


def _wrap(text: str, indent: int = 4) -> str:
    prefix = " " * indent
    return textwrap.fill(text, width=80, initial_indent=prefix, subsequent_indent=prefix)


async def _print_state(store: ConsultationStore, session_id: str) -> None:
    """Read final blackboard state and pretty-print every node's output."""
    state = await store.load(session_id)
    if state is None:
        print("  (state not found)")
        return

    visit = state.visit

    # ── Differential ──────────────────────────────────────────────────────────
    print("\n  [DIFFERENTIAL]")
    if visit.differential:
        for h in sorted(visit.differential, key=lambda x: -x.confidence):
            supporting = ", ".join(h.supporting[:3]) or "-"
            print(f"    {h.confidence:.0%}  {h.condition}  [{supporting}]")
    else:
        print("    (empty)")

    # ── Recommended tests ─────────────────────────────────────────────────────
    print("\n  [RECOMMENDED TESTS]")
    if visit.recommended_tests:
        for t in visit.recommended_tests:
            print(f"    • {t.name}  — {t.rationale}")
    else:
        print("    (none)")

    # ── Evidence / RAG ────────────────────────────────────────────────────────
    print("\n  [RETRIEVED EVIDENCE]")
    if visit.evidence:
        for e in visit.evidence:
            score = f"{e.quality_score:.2f}" if e.quality_score is not None else "  - "
            print(f"    [{score}] {e.title}")
            print(f"         source: {e.source}  | id: {e.identifier}")
            if e.study_type or e.published_year:
                print(f"         type: {e.study_type or '?'}  year: {e.published_year or '?'}")
            if e.summary:
                print(_wrap(e.summary, 9))
            if e.quality_notes:
                print(_wrap(f"appraisal: {e.quality_notes}", 9))
    else:
        print("    (none — RAG off or no results)")

    # ── Working diagnosis ─────────────────────────────────────────────────────
    print("\n  [WORKING DIAGNOSIS]")
    wd = visit.working_diagnosis
    if wd:
        print(f"    Condition  : {wd.condition}")
        print(f"    Confidence : {wd.confidence:.0%}")
        print(f"    Risk tier  : {wd.risk_tier.value}")
        print(f"    Reasoning  :")
        print(_wrap(wd.reasoning, 6))
        print(f"    Pathway    :")
        print(_wrap(wd.confirmation_pathway, 6))
    else:
        print("    (no working diagnosis — milestone did not converge)")

    # ── Report ────────────────────────────────────────────────────────────────
    print("\n  [REPORT]")
    report = visit.report
    if report and report.content:
        for line in report.content.splitlines():
            print("    " + line)
    else:
        print("    (no report)")


async def run_trace(label: str, use_pubmed: bool) -> None:
    print(f"\n{SEP2}")
    print(f"  {label}")
    print(f"  Vignette : {VIGNETTE.id}")
    print(f"  Model    : {REASONING_MODEL}")
    print(f"  RAG      : {'ON (PubMed)' if use_pubmed else 'OFF'}")
    print(f"  Safety   : OFF")
    print(SEP2)

    db = Database(":memory:")
    await db.connect()
    store = ConsultationStore(db)

    config = EvalConfig(
        name=label,
        reasoning_model=REASONING_MODEL,
        use_pubmed=use_pubmed,
    )
    service = _build_service(db, config)

    patient_gw  = make_gateway(
        models={ModelTier.FAST: PATIENT_MODEL, ModelTier.REASONING: PATIENT_MODEL}
    )
    responder = llm_patient_factory(patient_gw)(VIGNETTE)

    # ── Start ─────────────────────────────────────────────────────────────────
    state   = await service.start()
    session = state.session.session_id

    # Set patient context
    raw = await store.load(session)
    if raw and VIGNETTE.age:
        raw.patient.age  = VIGNETTE.age
        raw.patient.sex  = VIGNETTE.sex
        await store.patients.save(raw.patient)

    print(f"\n  PATIENT → {VIGNETTE.chief_complaint}\n")
    outcome = await service.send(session_id=session, message=VIGNETTE.chief_complaint)

    turn = 0
    while True:
        print(f"  SYSTEM  [{turn}] → {outcome.reply}")
        print()

        if outcome.escalated:
            print("  *** ESCALATED by safety guard ***")
            break
        if outcome.phase is DiagnosticPhase.COMPLETE:
            print("  *** COMPLETE ***")
            break

        answer = await responder.respond(question=outcome.reply, turn_index=turn)
        if answer is None:
            print("  (patient has nothing more to say)")
            break

        print(f"  PATIENT [{turn}] → {answer}\n")
        outcome = await service.send(session_id=session, message=answer)
        turn += 1
        if turn > 14:
            print("  (turn cap reached)")
            break

    # ── Print milestone results ───────────────────────────────────────────────
    print(f"\n{SEP}")
    print("  MILESTONE RESULTS")
    print(SEP)
    await _print_state(store, session)

    await db.close()


async def main() -> None:
    logging.basicConfig(
        level=logging.WARNING,
        format="%(levelname)s:%(name)s: %(message)s",
    )
    os.environ.setdefault("ENABLE_SAFETY_GUARD", "false")

    await run_trace("RUN 1 — RAG OFF", use_pubmed=False)
    await run_trace("RUN 2 — RAG ON  (PubMed)", use_pubmed=True)


if __name__ == "__main__":
    asyncio.run(main())
