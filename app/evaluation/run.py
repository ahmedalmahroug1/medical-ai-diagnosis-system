"""
app/evaluation/run.py
---------------------
The live evaluation entrypoint — this is what produces the real thesis numbers.

    python -m app.evaluation.run

It wires the OpenAI-backed service (so it needs OPENAI_API_KEY and will spend API
calls — each vignette is a full consultation plus the milestone), runs the sample
vignettes, and prints the accuracy + calibration report. Swap SAMPLE_VIGNETTES for
your clinician-reviewed set to produce the figures you cite.

Note: the service wiring here mirrors `build_service` in app/api/app.py. It is
duplicated rather than imported so this runner does not pull in FastAPI just to
run an evaluation.
"""

from __future__ import annotations

import asyncio
import logging

from app.config import settings
from app.evaluation.harness import EvaluationHarness
from app.evaluation.patient import llm_patient_factory
from app.evaluation.vignettes import SAMPLE_VIGNETTES
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from app.orchestration.service import ConsultationService
from app.paths.diagnosis import DiagnosisPath, Milestone
from app.paths.lab_review import LabReviewPath
from app.paths.treatment import TreatmentPath
from app.persistence.database import Database
from app.persistence.store import ConsultationStore
from app.routing import LLMClassifier, Router
from app.safety.guard import SafetyGuard

# The patient simulator model — fixed, and different from the system under test.
# Set to None to use the vignettes' scripted answers instead.
PATIENT_MODEL: str | None = "gpt-4o-mini"


async def main() -> None:
    logging.basicConfig(level=logging.WARNING)

    db = Database(":memory:")
    await db.connect()
    try:
        gateway = make_gateway()  # provider from LLM_PROVIDER (openai/ollama)
        store = ConsultationStore(db)
        guard = SafetyGuard(gateway)
        router = Router(LLMClassifier(gateway))
        router.register(DiagnosisPath(gateway, milestone=Milestone(
            gateway, retrievers=[], node_timeout_s=settings.MILESTONE_NODE_TIMEOUT_S)))
        router.register(TreatmentPath(gateway))
        router.register(LabReviewPath(gateway))
        service = ConsultationService(store=store, guard=guard, router=router)

        factory = None
        if PATIENT_MODEL:
            patient_gateway = make_gateway(models={
                ModelTier.FAST: PATIENT_MODEL,
                ModelTier.REASONING: PATIENT_MODEL,
            })
            factory = llm_patient_factory(patient_gateway)

        harness = EvaluationHarness(service, store, responder_factory=factory)
        report = await harness.run(SAMPLE_VIGNETTES)

        print()
        print(report.render())
        print()
        print("Per-case detail:")
        for p in report.predictions:
            verdict = "correct" if p.correct else ("escalated" if p.escalated else
                       ("no-converge" if not p.converged else "wrong"))
            print(
                f"  {p.vignette_id:<12} expected={p.expected_condition!r:35} "
                f"got={p.predicted_condition!r:35} conf={p.confidence:.2f}  [{verdict}]"
            )
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
