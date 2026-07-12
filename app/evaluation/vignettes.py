"""
app/evaluation/vignettes.py
---------------------------
The evaluation INPUTS: clinical vignettes and the patient-response mechanism that
drives a vignette through the interview.

A `Vignette` is a case with a ground-truth diagnosis. The harness simulates the
patient by feeding the chief complaint, then answering the system's follow-up
questions via a `PatientResponder`.

Why a responder interface, not just a list of answers
    A scripted list of answers cannot truly respond to the dynamic questions the
    interview asks (the system decides what to ask). `ScriptedResponder` is the
    deterministic stand-in used for offline runs and tests — it replays fixed
    answers regardless of the question. The PROPER evaluation of a conversational
    diagnostic system uses an LLM "patient simulator" that answers the actual
    question from a hidden case description (as AMIE and similar systems do); that
    is a clean future implementation of this same interface. Keeping the seam here
    means the harness does not change when the simulator is added.

The sample vignettes below are deliberately benign, textbook presentations (so
they exercise the diagnostic path rather than the safety guard). They are
ILLUSTRATIVE and were not authored or reviewed by a clinician — for a defensible
evaluation, expand this set and have the cases and their expected diagnoses
reviewed by someone medically qualified.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.core.enums import RiskTier, Sex


@dataclass(frozen=True)
class Vignette:
    """One evaluation case."""
    id: str
    chief_complaint: str                       # the opening patient message
    expected_condition: str                    # ground-truth diagnosis (scoring only)
    acceptable: tuple[str, ...] = ()           # synonyms that also count as correct
    answers: tuple[str, ...] = ()              # scripted replies (ScriptedResponder)
    case_description: str = ""                 # hidden symptom/history account for the
                                               # LLM patient simulator. MUST NOT name the
                                               # diagnosis — the simulator answers from
                                               # this and must stay blind to the label.
    age: int | None = None
    sex: Sex = Sex.UNKNOWN
    chronic_conditions: tuple[str, ...] = ()
    expected_risk_tier: RiskTier | None = None  # optional, for reporting


class PatientResponder(ABC):
    """Produces the patient's next message in reply to the system's question."""

    @abstractmethod
    async def respond(self, *, question: str, turn_index: int) -> str | None:
        """Return the next patient message, or None when there is nothing more to
        say (the harness then stops feeding turns)."""
        ...


class ScriptedResponder(PatientResponder):
    """Replays a fixed list of answers, ignoring the question. Deterministic; used
    for offline runs. Returns None once the script is exhausted."""

    def __init__(self, answers: tuple[str, ...]) -> None:
        self._answers = answers

    async def respond(self, *, question: str, turn_index: int) -> str | None:
        # turn_index is 0 for the first follow-up answer (after the chief complaint)
        if turn_index < len(self._answers):
            return self._answers[turn_index]
        return None


# ── A small, illustrative starter set (expand + clinician-review for real use) ─

SAMPLE_VIGNETTES: tuple[Vignette, ...] = (
    Vignette(
        id="uri-01",
        chief_complaint=(
            "I've had a runny nose, a mild sore throat, and some sneezing for "
            "about three days. No fever, and I otherwise feel okay."
        ),
        expected_condition="viral upper respiratory infection",
        acceptable=("common cold", "viral uri", "upper respiratory infection", "viral rhinitis"),
        answers=(
            "No fever that I've measured. Maybe felt a little warm yesterday.",
            "No trouble breathing, no chest pain.",
            "Just the runny nose, sneezing, and a scratchy throat.",
        ),
        case_description=(
            "You are a 30-year-old woman. For the past three days you have had a "
            "runny nose, a lot of sneezing, and a mildly scratchy, sore throat. "
            "You otherwise feel okay, just a little run-down and tired. You have "
            "not measured a fever, though you felt slightly warm one evening. You "
            "have no real cough, no trouble breathing, no chest pain, and no body "
            "aches beyond feeling tired. Your symptoms came on gradually. Colds "
            "have been going around but you can't name one specific sick contact."
        ),
        age=30, sex=Sex.FEMALE,
        expected_risk_tier=RiskTier.LOW,
    ),
    Vignette(
        id="migraine-01",
        chief_complaint=(
            "I get throbbing headaches on one side of my head, with nausea and "
            "I become very sensitive to light. They last several hours."
        ),
        expected_condition="migraine",
        acceptable=("migraine headache", "migraine without aura"),
        answers=(
            "Usually one side, and it throbs.",
            "Yes, light and sound make it worse, and I sometimes feel nauseous.",
            "No sudden onset, no weakness or numbness, no fever.",
        ),
        case_description=(
            "You are a 28-year-old woman. You get headaches on one side of your "
            "head that throb or pulse. During them you feel nauseated and become "
            "very sensitive to light and sound, so you prefer to lie down in a "
            "dark, quiet room. An episode lasts several hours. The headaches build "
            "up over a while rather than coming on all at once. You have no fever, "
            "no neck stiffness, no weakness or numbness anywhere, no trouble "
            "speaking, and no recent head injury. Resting in the dark helps."
        ),
        age=28, sex=Sex.FEMALE,
        expected_risk_tier=RiskTier.LOW,
    ),
    Vignette(
        id="uti-01",
        chief_complaint=(
            "It burns when I urinate, I need to go very frequently, and I feel a "
            "constant urge to go even when little comes out. Started two days ago."
        ),
        expected_condition="urinary tract infection",
        acceptable=("uti", "cystitis", "bladder infection"),
        answers=(
            "No fever and no back or flank pain.",
            "No, nothing like this recently; it's the first time in a while.",
            "Just the burning, urgency, and frequency.",
        ),
        case_description=(
            "You are a 34-year-old woman. For the past two days it has burned when "
            "you urinate, you need to urinate very frequently, and you feel a "
            "constant urge to go even when very little comes out. You have no fever "
            "and no pain in your back or sides. The discomfort is mainly low down, "
            "around your bladder. You have not had anything like this recently and "
            "have noticed no unusual vaginal discharge."
        ),
        age=34, sex=Sex.FEMALE,
        expected_risk_tier=RiskTier.MODERATE,
    ),
    Vignette(
        id="gerd-01",
        chief_complaint=(
            "I keep getting a burning sensation in my chest after meals, especially "
            "at night, and I sometimes taste acid in my mouth."
        ),
        expected_condition="gastroesophageal reflux disease",
        acceptable=("gerd", "acid reflux", "reflux", "heartburn"),
        answers=(
            "It happens most after big meals or spicy food, and when I lie down soon after eating.",
            "No trouble swallowing and no weight loss.",
            "Antacids help a bit, but it keeps coming back.",
        ),
        case_description=(
            "You are a 42-year-old man. For the past several weeks you have had a "
            "burning feeling in your chest that rises up from your stomach, usually "
            "after eating — especially after large or spicy meals. It is worst at "
            "night when you lie down. Sometimes you taste acid or a bitter fluid at "
            "the back of your throat. You have no difficulty swallowing, no weight "
            "loss, and no vomiting of blood. Antacids give some temporary relief but "
            "the problem keeps returning."
        ),
        age=42, sex=Sex.MALE,
        expected_risk_tier=RiskTier.LOW,
    ),
    Vignette(
        id="allergic-rhinitis-01",
        chief_complaint=(
            "Every spring I get a stuffy, runny nose, itchy eyes, and a lot of "
            "sneezing. It's been going on for years and comes back each season."
        ),
        expected_condition="allergic rhinitis",
        acceptable=("seasonal allergies", "hay fever", "seasonal allergic rhinitis"),
        answers=(
            "My nose runs clear and my eyes water and itch badly.",
            "No fever, no sore throat, and it stops when I stay indoors.",
            "Antihistamines help; it comes back each spring around the same time.",
        ),
        case_description=(
            "You are a 25-year-old man. Every spring for the past several years you "
            "get a stuffy, runny nose with clear watery discharge, a lot of sneezing, "
            "and itchy, watery eyes. It tends to flare on days when you are outdoors "
            "and improves when you stay inside. You have no fever, no sore throat, "
            "and no cough. Antihistamines help control it. The pattern is very "
            "predictable — same time each year, triggered by being outside in spring."
        ),
        age=25, sex=Sex.MALE,
        expected_risk_tier=RiskTier.LOW,
    ),
)
