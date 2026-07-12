"""
trace_rag_bug.py
----------------
لماذا تنهار gpt-4o مع RAG (60% -> 10%)؟ نشغّل حالات فاشلة فعلية عبر كامل
المسار (interview -> milestone مع PubMed) ونطبع كل مرحلة وسيطة:
  - الـ differential النهائي
  - query plan (الاستعلامات المرسلة لـ PubMed)
  - الأوراق المسترجعة + الـ appraisals
  - الـ synthesis brief (هذا ما يُغذّي working_dx)
  - working_dx: السبب + التشخيص النهائي

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    python trace_rag_bug.py
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
import textwrap

sys.path.insert(0, ".")
os.environ.setdefault("ENABLE_SAFETY_GUARD", "false")

from app.evaluation.benchmarks import load_ddxplus
from app.evaluation.compare import EvalConfig, _build_service
from app.evaluation.harness import EvaluationHarness
from app.evaluation.patient import llm_patient_factory
from app.execution import ExecutionReport
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from app.paths.diagnosis.milestone import Milestone
from app.persistence.database import Database
from app.persistence.store import ConsultationStore

SEP = "=" * 78

# الحالات الأسوأ مع gpt-4o + RAG
TARGET_IDS = {
    "ddxplus-038488",  # Stable angina -> exercise-induced asthma
    "ddxplus-040369",  # Influenza -> menopause hot flashes
    "ddxplus-003346",  # GERD -> asthma
}


class TracingMilestone(Milestone):
    """يلتقط آخر ExecutionReport لفحص النتائج الوسيطة."""
    last_report: ExecutionReport | None = None

    async def run(self, state):
        report = await self._executor.run(self._build_tasks(), state=state)
        TracingMilestone.last_report = report
        return self._finalize(state, report)


def _wrap(text: str, indent: int = 6) -> str:
    return textwrap.fill(str(text), width=92,
                         initial_indent=" " * indent, subsequent_indent=" " * indent)


def _dump_report(report: ExecutionReport) -> None:
    # 1) differential
    diff = report.result("differential")
    print("\n  [DIFFERENTIAL]")
    if diff:
        for h in diff.hypotheses:
            print(f"    - {h.condition} (conf {h.confidence:.2f})")

    # 2) query plan
    plan = report.result("query_plan")
    print("\n  [QUERY PLAN — sent to PubMed]")
    if plan and plan.queries:
        for q in plan.queries:
            print(f"    - hypo='{q.hypothesis}'  query='{q.query}'")
    else:
        print("    (no plan / fallback used)")

    # 3) retrieved + appraised evidence
    appraisals = report.result("evidence_appraise") or []
    print(f"\n  [APPRAISED EVIDENCE]  ({len(appraisals)} kept)")
    for a in appraisals:
        print(f"    [{a.quality_score:.2f}] {a.identifier}")
        print(_wrap(f"supports={a.supports} refutes={a.refutes}", 8))
        print(_wrap(f"finding: {a.key_finding or a.notes}", 8))

    # 4) synthesis brief (this feeds working_dx)
    synth = report.result("evidence_synthesis")
    print("\n  [SYNTHESIS BRIEF — what working_dx reads]")
    if synth and synth.by_hypothesis:
        for h in synth.by_hypothesis:
            print(f"    - {h.condition} [{h.strength}]")
            print(_wrap(f"key_finding: {h.key_finding}", 8))
        if synth.contradictions:
            print(_wrap(f"contradictions: {synth.contradictions}", 6))
        if synth.overall:
            print(_wrap(f"overall: {synth.overall}", 6))
    else:
        print(f"    overall: {synth.overall if synth else '(none)'}")

    # 5) final working dx
    wd = report.result("working_diagnosis")
    print("\n  [WORKING DIAGNOSIS]")
    if wd:
        print(f"    {wd.condition}  (conf {wd.confidence:.0%}, risk {wd.risk_tier.value})")
        print(_wrap(f"reasoning: {wd.reasoning}", 6))


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")

    vignettes = load_ddxplus("ddxplus", per_pathology=1, seed=0, non_emergent_only=True)
    targets = [v for v in vignettes if v.id in TARGET_IDS]

    patient_gw = make_gateway(models={ModelTier.FAST: "gpt-4o-mini", ModelTier.REASONING: "gpt-4o-mini"})
    config = EvalConfig(name="gpt-4o / RAG", reasoning_model="gpt-4o",
                        fast_model="gpt-4o-mini", use_pubmed=True, pubmed_max_results=5)

    for v in targets:
        print(f"\n{SEP}\n  CASE: {v.expected_condition}  (id {v.id})\n{SEP}")
        db = Database(":memory:")
        await db.connect()
        try:
            service = _build_service(db, config)
            # استبدل الـ Milestone بنسخة تلتقط النتائج
            from app.core.enums import Route
            diag_path = service._router._paths[Route.DIAGNOSIS]
            old = diag_path._milestone
            tracing = TracingMilestone(
                old._gateway, retrievers=old._retrievers, model=old._model,
                node_timeout_s=90,
            )
            diag_path._milestone = tracing

            store = ConsultationStore(db)
            harness = EvaluationHarness(service, store,
                                        responder_factory=llm_patient_factory(patient_gw))
            pred = await harness.run_one(v)
            print(f"\n  RESULT: expected={v.expected_condition!r} predicted={pred.predicted_condition!r} correct={pred.correct}")
            if TracingMilestone.last_report:
                _dump_report(TracingMilestone.last_report)
        finally:
            await db.close()


if __name__ == "__main__":
    asyncio.run(main())
