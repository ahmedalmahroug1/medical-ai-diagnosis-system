"""
app/evaluation/patient.py
-------------------------
An LLM-backed patient simulator — the proper way to evaluate a *conversational*
diagnostic system. It implements the `PatientResponder` interface from File 9, so
it drops into the existing harness with no changes to the scoring path.

Where `ScriptedResponder` replays fixed answers regardless of what the system
asks, this answers the system's ACTUAL questions, turn by turn, in character, from
a hidden case description. That makes the evaluation measure the interview itself
(does the system ask the right questions and converge?) rather than just
diagnosis-from-a-paragraph.

Two design points worth defending:

  * The simulator is BLIND to the label. It is given only `case_description` — a
    symptom/history-level account — never the vignette's `expected_condition`. A
    real patient does not know their diagnosis, and keeping the label out of the
    simulator means it structurally cannot leak the answer the system is being
    tested to reach. The expected condition is used ONLY for scoring, in the
    harness, after the conversation is over.

  * The patient and the doctor should be DIFFERENT, FIXED models across an
    experiment. If the patient model co-varies with the system model under test,
    you cannot attribute a result to the system. The comparison runner builds one
    patient gateway and reuses it for every configuration; see compare.py.

Each simulator instance is stateful for one consultation: it accumulates the
dialogue so its answers stay consistent. The harness creates a fresh instance per
vignette via a factory (`llm_patient_factory`).
"""

from __future__ import annotations

import logging

from app.core.enums import Sex
from app.evaluation.vignettes import PatientResponder, Vignette
from app.llm.base import LLMError, LLMGateway, LLMMessage, ModelTier

logger = logging.getLogger(__name__)


_SYSTEM_PROMPT = """\
You are role-playing a PATIENT talking to a doctor during a medical consultation.

Your situation — everything that is true about you. Answer ONLY from this; it is
all you know about your own body:
{case}

How to respond:
- Speak in the first person, the way an ordinary person would — no medical terms.
- Answer ONLY the question the doctor just asked. Keep it to 1-3 short sentences.
- Never state, name, or guess what condition or diagnosis you might have. You are
  the patient; figuring that out is the doctor's job.
- If the doctor asks about something not described in your situation, say you
  haven't noticed it or aren't sure. Do NOT invent new symptoms or details.
- Stay consistent with what you have already told the doctor.
- Do not ask the doctor questions or try to lead the conversation.
"""

# When the doctor asks the patient to enumerate ("tell me everything / list all your
# symptoms"), a real patient would give a fuller answer — the 1-3 sentence cap above
# would artificially starve the interview of information the patient plainly has.
# This variant lifts the cap for exactly those open questions. It changes ONLY how
# much the patient reveals when asked to list, never the label-blindness, and it is
# applied by the same simulator to every configuration, so comparisons stay fair.
_ENUMERATION_PROMPT = """\
You are role-playing a PATIENT talking to a doctor during a medical consultation.

Your situation — everything that is true about you. Answer ONLY from this; it is
all you know about your own body:
{case}

The doctor is asking you to describe your symptoms broadly. Answer like a real
patient would when asked this: go through your situation and mention ALL the
symptoms and relevant details you have noticed, in plain everyday language (you may
use several sentences). Rules:
- Speak in the first person; no medical terms; do not organise it like a list a
  doctor would write — just say what you've been feeling.
- Never state, name, or guess a diagnosis. Do NOT invent anything not in your
  situation.
- Do not ask the doctor questions.
"""

# Cues that the doctor's question is an open "tell me everything" prompt rather than
# a targeted yes/no. Kept deliberately broad and simple.
_ENUMERATION_CUES = (
    "everything", "every symptom", "all the symptom", "all your symptom",
    "all of your symptom", "list ", "what symptoms", "which symptoms",
    "any other symptom", "anything else", "tell me more about", "describe ",
    "what have you noticed", "what are you experiencing", "what's been going on",
    "what has been going on", "how are you feeling",
)


def _is_enumeration_question(question: str) -> bool:
    q = (question or "").lower()
    return any(cue in q for cue in _ENUMERATION_CUES)


class LLMPatientSimulator(PatientResponder):
    """Answers the system's interview questions in character, from a hidden case."""

    def __init__(
        self,
        gateway: LLMGateway,
        vignette: Vignette,
        *,
        model: ModelTier = ModelTier.FAST,
        max_reply_chars: int = 500,
    ) -> None:
        self._gateway = gateway
        # Note: vignette.expected_condition is deliberately NOT read here.
        self._case = (vignette.case_description or _fallback_case(vignette)).strip()
        self._model = model
        self._max_reply_chars = max_reply_chars
        self._history: list[LLMMessage] = []  # alternating user(doctor)/assistant(patient)

    async def respond(self, *, question: str, turn_index: int) -> str | None:
        # On an open "tell me everything" question, a real patient enumerates — use
        # the fuller prompt and a larger length budget so the interview is not
        # starved of information the patient plainly has. Targeted questions keep the
        # tight 1-3 sentence behaviour.
        enumerate_now = _is_enumeration_question(question)
        system = (_ENUMERATION_PROMPT if enumerate_now else _SYSTEM_PROMPT).format(case=self._case)
        cap = self._max_reply_chars * 3 if enumerate_now else self._max_reply_chars
        try:
            raw = await self._gateway.complete_text(
                system=system,
                user=question,
                history=tuple(self._history),
                model=self._model,
            )
        except LLMError as exc:
            # If the simulated patient fails, end the interview gracefully rather
            # than crashing the whole evaluation run.
            logger.warning("patient simulator failed on turn %d: %s", turn_index, exc)
            return None

        reply = _clean_reply(raw, cap)
        # The doctor's question is a 'user' turn; the patient's reply is the
        # 'assistant' turn — from the model's point of view it is the patient.
        self._history.append(LLMMessage(role="user", content=question))
        self._history.append(LLMMessage(role="assistant", content=reply))
        return reply


def llm_patient_factory(gateway: LLMGateway, *, model: ModelTier = ModelTier.FAST):
    """Build a responder factory the harness can use to create a fresh simulator
    per vignette: EvaluationHarness(..., responder_factory=llm_patient_factory(gw))."""
    def factory(vignette: Vignette) -> PatientResponder:
        return LLMPatientSimulator(gateway, vignette, model=model)
    return factory


# ── Helpers ──────────────────────────────────────────────────────────────────

def _fallback_case(vignette: Vignette) -> str:
    """Construct a minimal case from the vignette's other fields when no
    `case_description` is provided, so older vignettes still drive the simulator.
    A purpose-written `case_description` is strongly preferred."""
    bits: list[str] = []
    demographics: list[str] = []
    if vignette.age is not None:
        demographics.append(f"{vignette.age} years old")
    if vignette.sex is not Sex.UNKNOWN:
        demographics.append(vignette.sex.value)
    if demographics:
        bits.append("You are " + ", ".join(demographics) + ".")
    if vignette.chronic_conditions:
        bits.append("You have these ongoing conditions: " + ", ".join(vignette.chronic_conditions) + ".")
    bits.append(f"You came to the doctor because: {vignette.chief_complaint}")
    if vignette.answers:
        bits.append("Other details you would share if asked: " + " ".join(vignette.answers))
    return "\n".join(bits)


def _clean_reply(text: str, max_chars: int) -> str:
    text = text.strip()
    for prefix in ("Patient:", "PATIENT:", "patient:", "Me:", "You:"):
        if text.startswith(prefix):
            text = text[len(prefix):].strip()
            break
    if len(text) >= 2 and text[0] in "\"'" and text[-1] == text[0]:
        text = text[1:-1].strip()
    if len(text) > max_chars:
        text = text[:max_chars].rstrip() + "…"
    return text or "I'm not sure."
