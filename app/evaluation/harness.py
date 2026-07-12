"""
app/evaluation/harness.py
-------------------------
The runner: drive each vignette through the REAL ConsultationService (guard →
router → diagnosis path → milestone), simulating the patient, and score the
outcome into a Prediction. `run()` aggregates the predictions into an
EvaluationReport (accuracy + calibration).

The harness is gateway-agnostic: it operates on whatever service it is given.
    - In tests it is given a service backed by a fake gateway, so the run is
      deterministic and offline — this proves the harness machinery, NOT the
      model's clinical accuracy (the model's answers are canned).
    - For real numbers (the thesis figures), it is given a service backed by the
      OpenAI gateway and run over a clinician-reviewed vignette set. THOSE numbers
      are what back or refute the "calibrated" claim. See app/evaluation/run.py.

Per vignette, the loop:
    1. start a fresh session;
    2. apply the vignette's patient context to the record;
    3. send the chief complaint, then answer each follow-up question via the
       PatientResponder, until the consultation reaches a working diagnosis,
       escalates, or runs out of answers / hits the turn cap;
    4. read the final working diagnosis and score it.

A scored case is `converged` if a working diagnosis was produced, `escalated` if
the safety guard interrupted instead, and `correct` if the working diagnosis
matches the expected condition (or an acceptable synonym).
"""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING
from collections.abc import Callable

from app.core.enums import DiagnosticPhase, Sex
from app.evaluation.metrics import (
    EvaluationReport,
    Prediction,
    build_report,
    condition_matches,
)
from app.evaluation.vignettes import PatientResponder, ScriptedResponder, Vignette

if TYPE_CHECKING:
    from app.orchestration.service import ConsultationService
    from app.persistence.store import ConsultationStore

logger = logging.getLogger(__name__)


class EvaluationHarness:
    """Runs vignettes through a ConsultationService and scores the results."""

    def __init__(
        self,
        service: ConsultationService,
        store: ConsultationStore,
        *,
        max_turns: int = 12,
        responder_factory: "Callable[[Vignette], PatientResponder] | None" = None,
    ) -> None:
        # `store` is used read-only here (to load final state and to write the
        # patient context); the service drives the turns.
        self._service = service
        self._store = store
        self._max_turns = max_turns
        # How to produce the simulated patient for each vignette. Default replays
        # the scripted answers; pass llm_patient_factory(gateway) to drive the
        # interview with the LLM patient simulator instead.
        self._responder_factory = responder_factory or (
            lambda v: ScriptedResponder(v.answers)
        )

    async def run(
        self, vignettes: tuple[Vignette, ...], *, n_bins: int = 5
    ) -> EvaluationReport:
        predictions = [await self.run_one(v) for v in vignettes]
        return build_report(predictions, n_bins=n_bins)

    async def run_one(
        self, vignette: Vignette, responder: PatientResponder | None = None
    ) -> Prediction:
        responder = responder or self._responder_factory(vignette)

        started = time.perf_counter()
        state = await self._service.start()
        session_id = state.session.session_id
        await self._apply_patient_context(session_id, vignette)

        escalated = await self._drive(session_id, vignette, responder)
        latency_s = time.perf_counter() - started

        final = await self._store.load(session_id)
        working = final.visit.working_diagnosis if final else None
        converged = working is not None
        predicted = working.condition if working else ""
        confidence = working.confidence if working else 0.0
        correct = converged and condition_matches(
            predicted, vignette.expected_condition, vignette.acceptable
        )

        return Prediction(
            vignette_id=vignette.id,
            expected_condition=vignette.expected_condition,
            predicted_condition=predicted,
            confidence=confidence,
            correct=correct,
            converged=converged,
            escalated=escalated,
            risk_tier=working.risk_tier.value if working else None,
            latency_s=latency_s,
        )

    # ── Internals ──────────────────────────────────────────────────────────────

    async def _drive(
        self, session_id: str, vignette: Vignette, responder: PatientResponder
    ) -> bool:
        """Feed the chief complaint and the patient's answers until the
        consultation completes, escalates, or runs out. Returns whether it
        escalated."""
        outcome = await self._service.send(session_id=session_id, message=vignette.chief_complaint)
        if outcome.escalated:
            return True
        if outcome.phase is DiagnosticPhase.COMPLETE:
            return False

        for turn_index in range(self._max_turns):
            answer = await responder.respond(question=outcome.reply, turn_index=turn_index)
            if answer is None:
                break
            outcome = await self._service.send(session_id=session_id, message=answer)
            if outcome.escalated:
                return True
            if outcome.phase is DiagnosticPhase.COMPLETE:
                break
        return False

    async def _apply_patient_context(self, session_id: str, vignette: Vignette) -> None:
        if (
            vignette.age is None
            and vignette.sex is Sex.UNKNOWN
            and not vignette.chronic_conditions
        ):
            return
        state = await self._store.load(session_id)
        if state is None:
            return
        patient = state.patient
        patient.age = vignette.age
        patient.sex = vignette.sex
        patient.chronic_conditions = list(vignette.chronic_conditions)
        await self._store.patients.save(patient)
