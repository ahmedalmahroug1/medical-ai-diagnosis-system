"""
show_full_trace.py
------------------
أعمق تتبّع للنظام على حالة واحدة من DDXPlus. يطبع لكل دور:
  1) Chief complaint
  2) كل سؤال يسأله النظام
  3) كل جواب من المريض المحاكى
  4) الـ differential بعد كل دور (من state.visit.differential)
  5) الـ differential قبل الـ milestone (لحظة التقارب)
  6) Evidence synthesis (RAG: by-hypothesis brief + المراجع)
  7) Working diagnosis (condition/confidence/risk/reasoning/pathway)
  8) Top-10 النهائي (التفاضل المرتّب)

يبني الخدمة يدوياً مع Milestone موصّل (instrumented) لالتقاط المراحل الداخلية.
RAG مفعّل (PubMed) كي تظهر خطوة evidence synthesis فعلاً.

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python show_full_trace.py [case_id]
"""
from __future__ import annotations

import asyncio
import os
import sys
import textwrap

sys.path.insert(0, ".")
os.environ.setdefault("ENABLE_SAFETY_GUARD", "false")

from app.config import settings
from app.core.enums import DiagnosticPhase
from app.evaluation.benchmarks import load_ddxplus
from app.evaluation.metrics import condition_matches
from app.evaluation.patient import llm_patient_factory
from app.execution import TaskContext
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from app.orchestration.service import ConsultationService
from app.paths.diagnosis import DiagnosisPath, Milestone
from app.paths.diagnosis.pubmed import PubMedRetriever
from app.paths.treatment import TreatmentPath
from app.persistence.database import Database
from app.persistence.store import ConsultationStore
from app.routing import LLMClassifier, Router
from app.safety.guard import SafetyGuard

DEFAULT_CASE = "ddxplus-043428"   # Bronchospasm / acute asthma exacerbation
MAX_TURNS = 12


def W(text, indent="        "):
    text = " ".join((text or "").split())
    return textwrap.fill(text, width=92, initial_indent=indent, subsequent_indent=indent)


def render_diff(hyps, indent="        "):
    if not hyps:
        return indent + "(none)"
    out = []
    for h in sorted(hyps, key=lambda x: x.confidence, reverse=True):
        out.append(f"{indent}- {h.condition:48s} {h.confidence:.2f}")
        sup = getattr(h, "supporting", None) or []
        ag = getattr(h, "against", None) or []
        if sup:
            out.append(f"{indent}    + supports: {', '.join(str(s) for s in sup)[:120]}")
        if ag:
            out.append(f"{indent}    - against:  {', '.join(str(s) for s in ag)[:120]}")
    return "\n".join(out)


class InstrumentedMilestone(Milestone):
    """Captures the internal pipeline stages for display."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.cap = {}

    async def run(self, state):
        # (5) differential as it stood the moment the interview converged
        self.cap["diff_before"] = list(state.visit.differential)
        return await super().run(state)

    async def _node_differential(self, ctx: TaskContext):
        result = await super()._node_differential(ctx)
        self.cap["diff_consolidated"] = result.hypotheses
        self.cap["diff_summary"] = getattr(result, "summary", "")
        return result

    async def _node_query_plan(self, ctx: TaskContext):
        result = await super()._node_query_plan(ctx)
        self.cap["queries"] = list(getattr(result, "queries", []) or [])
        return result

    async def _node_evidence_appraise(self, ctx: TaskContext):
        result = await super()._node_evidence_appraise(ctx)
        self.cap["appraisals"] = list(result or [])
        self.cap["evidence_items"] = list(ctx.state.visit.evidence)
        return result

    async def _node_evidence_synthesis(self, ctx: TaskContext):
        result = await super()._node_evidence_synthesis(ctx)
        self.cap["synthesis"] = result
        return result


def build_service(db, milestone, gateway):
    store = ConsultationStore(db)
    guard = SafetyGuard(gateway)
    router = Router(LLMClassifier(gateway))
    router.register(DiagnosisPath(gateway, milestone=milestone))
    router.register(TreatmentPath(gateway))
    return ConsultationService(store=store, guard=guard, router=router)


async def main():
    case_id = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_CASE
    vigs = load_ddxplus("ddxplus", per_pathology=3, seed=0, non_emergent_only=True)
    by_id = {v.id: v for v in vigs}
    v = by_id.get(case_id) or vigs[0]

    gateway = make_gateway(models={ModelTier.FAST: "gpt-4o-mini",
                                   ModelTier.REASONING: "gpt-4o-mini"})
    patient_gw = make_gateway(models={ModelTier.FAST: "gpt-4o-mini",
                                      ModelTier.REASONING: "gpt-4o-mini"})
    retrievers = [PubMedRetriever(max_results=5)]
    milestone = InstrumentedMilestone(gateway, retrievers=retrievers,
                                      node_timeout_s=settings.MILESTONE_NODE_TIMEOUT_S)

    db = Database(":memory:")
    await db.connect()
    try:
        service = build_service(db, milestone, gateway)
        store = ConsultationStore(db)

        print("=" * 96)
        print(f"FULL TRACE — {v.id}  |  system+patient = gpt-4o-mini  |  RAG = PubMed ON")
        print(f"EXPECTED (hidden from system & patient): {v.expected_condition}")
        demo = []
        if v.age is not None: demo.append(f"{v.age}y")
        if v.sex.value != "unknown": demo.append(v.sex.value)
        if v.chronic_conditions: demo.append("chronic: " + ", ".join(v.chronic_conditions))
        if demo: print("Demographics: " + " | ".join(demo))
        print("=" * 96)

        state = await service.start()
        sid = state.session.session_id
        st = await store.load(sid)
        if st is not None:
            st.patient.age = v.age
            st.patient.sex = v.sex
            st.patient.chronic_conditions = list(v.chronic_conditions)
            await store.patients.save(st.patient)

        responder = llm_patient_factory(patient_gw)(v)

        # ── (1) Chief complaint ──────────────────────────────────────────────
        print("\n### (1) CHIEF COMPLAINT")
        print(W(v.chief_complaint))
        outcome = await service.send(session_id=sid, message=v.chief_complaint)

        turn = 0
        while True:
            cur = await store.load(sid)
            diff_now = cur.visit.differential if cur else []

            if outcome.escalated:
                print("\n>>> ESCALATED (safety guard) <<<")
                break

            if outcome.phase is DiagnosticPhase.COMPLETE:
                # The milestone has just run inside this send().
                print(f"\n### (2) DOCTOR-AI [turn {turn+1}] — convergence/milestone reply")
                print(W(outcome.reply))
                break

            # ── (2) system question ─────────────────────────────────────────
            print(f"\n### (2) DOCTOR-AI asks [turn {turn+1}]")
            print(W(outcome.reply))
            # ── (4) differential after this turn ────────────────────────────
            print(f"--- (4) DIFFERENTIAL after turn {turn+1} ({len(diff_now)} hyps)")
            print(render_diff(diff_now))

            if turn >= MAX_TURNS:
                print("       (hit max turns)")
                break
            answer = await responder.respond(question=outcome.reply, turn_index=turn)
            if answer is None:
                print("       (patient had nothing more to say)")
                break
            # ── (3) patient answer ──────────────────────────────────────────
            print(f"### (3) PATIENT answers [turn {turn+1}]")
            print(W(answer, indent="          "))
            outcome = await service.send(session_id=sid, message=answer)
            turn += 1

        cap = milestone.cap

        # ── (5) differential before milestone ────────────────────────────────
        print("\n" + "=" * 96)
        print("### (5) DIFFERENTIAL just BEFORE milestone (interview output)")
        print(render_diff(cap.get("diff_before", [])))
        print("\n### (5b) DIFFERENTIAL consolidated by milestone's first node")
        print(render_diff(cap.get("diff_consolidated", [])))
        if cap.get("diff_summary"):
            print(W("summary: " + str(cap["diff_summary"]), indent="    "))

        # ── query plan + retrieved evidence ──────────────────────────────────
        qs = cap.get("queries", [])
        if qs:
            print("\n### (RAG) PLANNED PUBMED QUERIES")
            for q in qs:
                hyp = getattr(q, "hypothesis", "")
                qry = getattr(q, "query", "")
                print(W(f"[{hyp}] -> {qry}", indent="    "))
        ev = cap.get("evidence_items", [])
        print(f"\n### (RAG) RETRIEVED & KEPT PAPERS: {len(ev)}")
        for it in ev[:8]:
            yr = it.published_year or "n/a"
            print(W(f"[{it.identifier}] {it.title} ({yr})", indent="    "))
            if it.quality_notes:
                print(W("finding: " + it.quality_notes, indent="        "))

        # ── (6) evidence synthesis ──────────────────────────────────────────
        syn = cap.get("synthesis")
        print("\n### (6) EVIDENCE SYNTHESIS (by hypothesis)")
        if syn and getattr(syn, "by_hypothesis", None):
            for h in syn.by_hypothesis:
                sup = ", ".join(h.supporting_refs) or "-"
                ref = ", ".join(h.refuting_refs) or "-"
                print(f"    - {h.condition} [{h.strength or 'n/a'}]")
                print(W(f"supporting: {sup} | refuting: {ref}", indent="        "))
                if h.key_finding:
                    print(W("key finding: " + h.key_finding, indent="        "))
            if getattr(syn, "contradictions", ""):
                print(W("contradictions: " + syn.contradictions, indent="    "))
            if getattr(syn, "overall", ""):
                print(W("overall: " + syn.overall, indent="    "))
        else:
            ov = getattr(syn, "overall", "") if syn else ""
            print(W(f"(no by-hypothesis evidence) {ov}", indent="    "))

        # ── (7) working diagnosis ───────────────────────────────────────────
        final = await store.load(sid)
        wd = final.visit.working_diagnosis if final else None
        print("\n### (7) WORKING DIAGNOSIS")
        if wd is None:
            print("    (none produced)")
        else:
            hit = condition_matches(wd.condition, v.expected_condition, v.acceptable)
            print(f"    condition:   {wd.condition}")
            print(f"    confidence:  {wd.confidence:.2f}")
            print(f"    risk_tier:   {wd.risk_tier.value}")
            print(f"    verdict:     {'CORRECT' if hit else 'WRONG'}  (expected: {v.expected_condition})")
            print(W("reasoning: " + (wd.reasoning or ""), indent="        "))
            print(W("confirmation_pathway: " + (wd.confirmation_pathway or ""), indent="        "))

            # ── (8) top-10 final ────────────────────────────────────────────
            print("\n### (8) FINAL TOP-10 (ranked differential)")
            ranked = sorted(wd.differential, key=lambda h: h.confidence, reverse=True)
            for i, h in enumerate(ranked[:10], 1):
                mark = " <== expected" if condition_matches(h.condition, v.expected_condition, v.acceptable) else ""
                print(f"    {i:2d}. {h.condition:48s} {h.confidence:.2f}{mark}")
            print(f"    (total candidates: {len(ranked)})")
        print("=" * 96)
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
