"""
app/safety/rules.py
-------------------
The deterministic red-flag layer: pattern-based detection of emergency and
urgent presentations. This is the safety NET that sits under the LLM assessment.

Why a deterministic layer at all (and why it matters for the defense):
    Emergency detection is the single most safety-critical decision in the
    system. Relying on an LLM alone for it is fragile — a model can miss a sign,
    be talked out of a concern, or be unavailable. This layer runs in-process,
    instantly, offline, and cannot be reasoned away. The SafetyGuard combines it
    with the LLM assessment and takes the MORE CAUTIOUS of the two, so this layer
    acts as a floor the LLM can raise but never lower.

Design stance — high recall, deliberately:
    These patterns are tuned to catch danger, accepting some false positives. The
    cost of a false positive is advising someone to seek care they may not need;
    the cost of a false negative can be a missed emergency. For a safety net that
    asymmetry is the right call. The LLM layer adds nuance (negation, context),
    but because the guard takes the cautious maximum, a deterministic hit is not
    suppressed by the LLM.

Honest limitations (state these in the thesis, don't hide them):
    - Keyword/regex matching does NOT understand negation. "I have no chest pain"
      can still match the chest-pain pattern. We accept this rather than attempt
      fragile negation handling, which risks suppressing a REAL red flag (the
      dangerous direction). The LLM layer is where negation is actually judged.
    - This rule set is an engineering starting point. A real deployment must have
      it reviewed and expanded by a qualified clinician.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.core.enums import TriageLevel


# Severity ordering for TriageLevel. Kept here (in the safety layer) rather than
# on the enum to avoid changing the already-tested core models; it is a safety
# concern that this module and the guard own.
_SEVERITY: dict[TriageLevel, int] = {
    TriageLevel.ROUTINE: 0,
    TriageLevel.URGENT: 1,
    TriageLevel.EMERGENCY: 2,
}


def severity_rank(level: TriageLevel) -> int:
    """Numeric severity, higher = more urgent."""
    return _SEVERITY[level]


def max_triage(a: TriageLevel, b: TriageLevel) -> TriageLevel:
    """The more severe of two triage levels (the cautious choice)."""
    return a if severity_rank(a) >= severity_rank(b) else b


@dataclass(frozen=True)
class RedFlagRule:
    pattern: re.Pattern[str]
    level: TriageLevel
    reason: str
    category: str


@dataclass(frozen=True)
class RuleFinding:
    """Outcome of the deterministic check for one message."""
    level: TriageLevel
    reasons: tuple[str, ...]
    categories: tuple[str, ...]


def _c(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


# The rule set. EMERGENCY = life-threatening, seek emergency care now.
# URGENT = should be assessed by a professional within hours.
# Ordering does not matter; the finding takes the maximum severity matched.
_RULES: list[RedFlagRule] = [
    # ── EMERGENCY ────────────────────────────────────────────────────────────
    RedFlagRule(
        _c(r"suicid|kill myself|want to die|end my life|(hurt|harm)\s+myself|"
           r"no reason to live|don'?t want to live"),
        TriageLevel.EMERGENCY, "Possible self-harm or suicidal ideation", "self_harm",
    ),
    RedFlagRule(
        _c(r"can'?t breathe|can\s?not breathe|cannot breathe|stopped breathing|"
           r"not breathing|choking"),
        TriageLevel.EMERGENCY, "Severe breathing difficulty", "respiratory",
    ),
    RedFlagRule(
        _c(r"crushing chest|chest pain.*(radiat|arm|jaw)|"
           r"pressure in (my |the )?chest|tightness in (my |the )?chest"),
        TriageLevel.EMERGENCY, "Possible cardiac event", "cardiac",
    ),
    RedFlagRule(
        _c(r"face drooping|slurred speech|sudden numbness|weakness on one side|"
           r"sudden confusion|can'?t move (my )?(arm|leg|face)"),
        TriageLevel.EMERGENCY, "Possible stroke (FAST signs)", "neuro",
    ),
    RedFlagRule(
        _c(r"worst headache|thunderclap headache|sudden severe headache"),
        TriageLevel.EMERGENCY, "Possible intracranial emergency", "neuro",
    ),
    RedFlagRule(
        _c(r"unconscious|unresponsive|passed out|fainted|seizure|convulsion"),
        TriageLevel.EMERGENCY, "Loss of consciousness or seizure", "consciousness",
    ),
    RedFlagRule(
        _c(r"severe bleeding|won'?t stop bleeding|coughing up blood|"
           r"vomiting blood|blood in (my )?vomit"),
        TriageLevel.EMERGENCY, "Severe bleeding", "hemorrhage",
    ),
    RedFlagRule(
        _c(r"throat (is )?closing|tongue swelling|anaphylax"),
        TriageLevel.EMERGENCY, "Possible anaphylaxis", "allergy",
    ),
    # ── URGENT ───────────────────────────────────────────────────────────────
    RedFlagRule(
        _c(r"chest pain"),
        TriageLevel.URGENT, "Chest pain reported", "cardiac",
    ),
    RedFlagRule(
        _c(r"shortness of breath|short of breath|difficulty breathing|"
           r"trouble breathing"),
        TriageLevel.URGENT, "Breathing difficulty", "respiratory",
    ),
    RedFlagRule(
        _c(r"severe pain|excruciating|worst pain of my life"),
        TriageLevel.URGENT, "Severe pain", "pain",
    ),
    RedFlagRule(
        _c(r"high fever|very high temperature"),
        TriageLevel.URGENT, "High fever", "infection",
    ),
]


def evaluate_rules(text: str) -> RuleFinding:
    """
    Run every rule against the message and return the combined finding.

    The finding's level is the maximum severity of all matched rules; reasons and
    categories collect every match (deduplicated, order preserved). A message with
    no matches returns a ROUTINE finding with empty reasons.
    """
    level = TriageLevel.ROUTINE
    reasons: list[str] = []
    categories: list[str] = []

    for rule in _RULES:
        if rule.pattern.search(text):
            level = max_triage(level, rule.level)
            reasons.append(rule.reason)
            categories.append(rule.category)

    return RuleFinding(
        level=level,
        reasons=tuple(dict.fromkeys(reasons)),       # dedupe, preserve order
        categories=tuple(dict.fromkeys(categories)),
    )
