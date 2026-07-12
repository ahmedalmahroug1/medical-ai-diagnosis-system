"""
app/evaluation/metrics.py
-------------------------
The scoring math for the evaluation harness: diagnostic accuracy and, crucially,
CALIBRATION. This is the module that lets the "calibrated working diagnosis" claim
be backed with numbers instead of asserted.

It is pure and standard-library only — no pydantic, no LLM — so it can be unit
tested deterministically and the numbers can be trusted independently of the rest
of the system.

Calibration, briefly: a system is well-calibrated if, among the cases where it
says "0.7 confident", it is right about 70% of the time. We measure this two ways:
    - Brier score: mean squared error between the stated confidence and the
      outcome (1 if correct, 0 if not). Lower is better; 0 is perfect.
    - Expected Calibration Error (ECE): bin predictions by confidence, and average
      |accuracy − mean confidence| across bins, weighted by bin size. Lower is
      better. The per-bin reliability table is what you put in the thesis.

Both are computed over CONVERGED predictions only — a case that escalated or
failed to reach a working diagnosis has no confidence to calibrate.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Prediction:
    """One scored case: what the system concluded versus the ground truth."""
    vignette_id: str
    expected_condition: str
    predicted_condition: str
    confidence: float
    correct: bool
    converged: bool          # did it reach a working diagnosis at all?
    escalated: bool = False  # did the safety guard interrupt instead?
    risk_tier: str | None = None
    latency_s: float | None = None  # wall-clock time for the whole consultation


@dataclass(frozen=True)
class CalibrationBin:
    low: float
    high: float
    count: int
    mean_confidence: float
    accuracy: float


@dataclass(frozen=True)
class EvaluationReport:
    n: int
    converged: int
    escalated: int
    top1_accuracy: float
    brier: float
    ece: float
    bins: list[CalibrationBin]
    mean_latency_s: float
    median_latency_s: float
    predictions: list[Prediction] = field(default_factory=list)

    def render(self) -> str:
        lines = [
            "Evaluation report",
            f"  vignettes:       {self.n}",
            f"  converged:       {self.converged}",
            f"  escalated:       {self.escalated}",
            f"  top-1 accuracy:  {_fmt(self.top1_accuracy)}   (over converged)",
            f"  Brier score:     {_fmt(self.brier)}   (lower is better, 0 = perfect)",
            f"  ECE:             {_fmt(self.ece)}   (lower is better, 0 = perfect)",
            f"  mean latency:    {_fmt(self.mean_latency_s)} s",
            f"  median latency:  {_fmt(self.median_latency_s)} s",
            "",
            "Reliability (confidence bin -> accuracy):",
        ]
        for b in self.bins:
            bracket = "]" if b.high >= 1.0 else ")"
            label = f"  [{b.low:.1f}-{b.high:.1f}{bracket}"
            if b.count:
                lines.append(f"{label:<14} n={b.count:<3} conf={b.mean_confidence:.2f}  acc={b.accuracy:.2f}")
            else:
                lines.append(f"{label:<14} n=0   (empty)")
        return "\n".join(lines)


# ── Matching ──────────────────────────────────────────────────────────────────

def normalize(text: str) -> str:
    """Lowercase, strip punctuation, collapse whitespace — for lenient matching."""
    text = text.lower()
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def condition_matches(
    predicted: str, expected: str, acceptable: tuple[str, ...] = ()
) -> bool:
    """
    Whether `predicted` counts as the `expected` condition (or one of the
    `acceptable` synonyms). Matching is intentionally lenient — normalized, and
    true if either string contains the other — because model phrasing varies
    ("viral pharyngitis" vs "pharyngitis"). For precise control over synonyms,
    list them in the vignette's `acceptable` field rather than relying on the
    substring heuristic.
    """
    p = normalize(predicted)
    if not p:
        return False
    for candidate in (expected, *acceptable):
        n = normalize(candidate)
        if n and (n == p or n in p or p in n):
            return True
    return False


# ── Metrics ───────────────────────────────────────────────────────────────────

def _converged(preds: list[Prediction]) -> list[Prediction]:
    return [p for p in preds if p.converged]


def top1_accuracy(preds: list[Prediction]) -> float:
    conv = _converged(preds)
    if not conv:
        return float("nan")
    return sum(1 for p in conv if p.correct) / len(conv)


def brier_score(preds: list[Prediction]) -> float:
    conv = _converged(preds)
    if not conv:
        return float("nan")
    return sum((p.confidence - (1.0 if p.correct else 0.0)) ** 2 for p in conv) / len(conv)


def calibration_bins(preds: list[Prediction], n_bins: int = 5) -> list[CalibrationBin]:
    conv = _converged(preds)
    bins: list[CalibrationBin] = []
    for i in range(n_bins):
        low, high = i / n_bins, (i + 1) / n_bins
        if i < n_bins - 1:
            members = [p for p in conv if low <= p.confidence < high]
        else:  # last bin includes the right edge so confidence == 1.0 is counted
            members = [p for p in conv if low <= p.confidence <= high]
        count = len(members)
        if count:
            mean_c = sum(p.confidence for p in members) / count
            acc = sum(1 for p in members if p.correct) / count
        else:
            mean_c = acc = 0.0
        bins.append(CalibrationBin(low, high, count, mean_c, acc))
    return bins


def expected_calibration_error(preds: list[Prediction], n_bins: int = 5) -> float:
    conv = _converged(preds)
    if not conv:
        return float("nan")
    n = len(conv)
    return sum(
        (b.count / n) * abs(b.accuracy - b.mean_confidence)
        for b in calibration_bins(preds, n_bins)
        if b.count
    )


def build_report(preds: list[Prediction], *, n_bins: int = 5) -> EvaluationReport:
    latencies = [p.latency_s for p in preds if p.latency_s is not None]
    return EvaluationReport(
        n=len(preds),
        converged=sum(1 for p in preds if p.converged),
        escalated=sum(1 for p in preds if p.escalated),
        top1_accuracy=top1_accuracy(preds),
        brier=brier_score(preds),
        ece=expected_calibration_error(preds, n_bins),
        bins=calibration_bins(preds, n_bins),
        mean_latency_s=(sum(latencies) / len(latencies)) if latencies else float("nan"),
        median_latency_s=_median(latencies) if latencies else float("nan"),
        predictions=list(preds),
    )


def _median(values: list[float]) -> float:
    if not values:
        return float("nan")
    s = sorted(values)
    mid = len(s) // 2
    if len(s) % 2:
        return s[mid]
    return (s[mid - 1] + s[mid]) / 2


def _fmt(x: float) -> str:
    return "n/a" if x != x else f"{x:.3f}"  # x != x is True only for NaN
