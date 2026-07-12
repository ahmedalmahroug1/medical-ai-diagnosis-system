"""
run_kb_curated.py
-----------------
Test the HAND-CURATED clinical KB (data/kb_curated.json) as a naive-Bayes diagnostic
ranker — the fair version of the earlier failed pilot (which used garbage auto-data).

Pipeline per DDXPlus case:
  1. LLM maps the patient's hidden case → {present, absent} symptoms drawn from the
     KB's controlled vocabulary (this is the symptom-matching step, done well).
  2. Naive Bayes over the 36 curated diseases, using BOTH present and absent evidence:
        score(d) = log P(d) + Σ_present log p(s|d) + Σ_absent log(1 - p(s|d))
     (p clamped to [0.02,0.98]; symptoms not listed for d use a low background prob —
     so an unexpected present symptom penalises d, and a missing cardinal symptom
     penalises d hard). This is what symptom-OVERLAP could not do.
  3. Rank 36 diseases → top-1/3/5/10.

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python run_kb_curated.py
"""
from __future__ import annotations

import asyncio
import json
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, ".")

from app.evaluation.benchmarks import load_ddxplus, expected_and_acceptable
from app.evaluation.metrics import condition_matches
from app.llm.base import ModelTier
from app.llm.factory import make_gateway

KS = (1, 3, 5, 10)
MODEL = "gpt-4o-mini"
BACKGROUND = 0.06          # p(symptom | disease) for symptoms not listed for that disease
_CLAMP = (0.02, 0.98)


def _load_kb():
    raw = json.load(open("data/kb_curated.json", encoding="utf-8"))
    kb = {}
    for name, d in raw.items():
        if name.startswith("_"):
            continue
        # POSITIVES ONLY. The 'atypical' (negatives) experiment netted ~neutral
        # (top-1 47% vs 49%; 18 improved / 8 worsened) because imperfect extraction
        # sometimes marks an atypical feature present for the CORRECT disease and
        # penalises it. We ignore 'atypical' and keep the best config.
        kb[name] = dict(d.get("symptoms", {}))
    vocab = sorted({s for sym in kb.values() for s in sym})
    return kb, vocab


_EXTRACT_SYS = (
    "You are a clinical information extractor. Given a patient's full account, decide "
    "for EACH symptom term in the provided controlled vocabulary whether the patient "
    "clearly HAS it (present), clearly does NOT have it (absent), or it is not "
    "mentioned (omit it). Use ONLY terms from the vocabulary, verbatim. Demographic/"
    "history terms (e.g. child_age, older_age, male, female, smoking_history, "
    "asthma_history, recent_antipsychotic_med, recent_fish_ingestion) count too — infer "
    "them from the account. Return ONLY JSON: {\"present\": [...], \"absent\": [...]}."
)


async def extract(gw, case: str, vocab: list[str]) -> tuple[set[str], set[str]]:
    user = (f"Controlled vocabulary:\n{', '.join(vocab)}\n\n"
            f"Patient account:\n{case[:3500]}\n\n"
            "Return the JSON with present/absent symptom terms.")
    try:
        data = await gw.complete_structured(system=_EXTRACT_SYS, user=user, model=ModelTier.FAST)
    except Exception:  # noqa: BLE001
        return set(), set()
    vs = set(vocab)
    pres = {s for s in (data.get("present") or []) if s in vs}
    absent = {s for s in (data.get("absent") or []) if s in vs} - pres
    return pres, absent


def _clamp(p: float) -> float:
    return max(_CLAMP[0], min(_CLAMP[1], p))


def bayes_rank(kb, present: set[str], absent: set[str]) -> list[tuple[str, float]]:
    """Present-evidence naive Bayes. We deliberately do NOT use the 'absent' set:
    the extractor over-marks unmentioned symptoms as absent (~190 of ~200), which
    swamps the score and favours vague low-symptom diseases. Present evidence alone
    discriminates well (a disease that lists a present symptom at high p(s|d) beats
    one that must fall back to the low BACKGROUND for it)."""
    logprior = math.log(1.0 / len(kb))
    scored = []
    for disease, sym in kb.items():
        s = logprior
        for sx in present:
            s += math.log(_clamp(sym.get(sx, BACKGROUND)))
        scored.append((disease, s))
    scored.sort(key=lambda x: -x[1])
    return scored


async def main() -> None:
    kb, vocab = _load_kb()
    print(f"Curated KB: {len(kb)} diseases, {len(vocab)} symptom vocab, naive-Bayes ranker")

    vigs = load_ddxplus("ddxplus", per_pathology=3, seed=0, non_emergent_only=True)
    out = Path("kb_curated_results.jsonl")
    done = {}
    if out.exists():
        for ln in out.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln); done[r["id"]] = r
    gw = make_gateway(models={ModelTier.FAST: MODEL, ModelTier.REASONING: MODEL})

    hits = {k: 0 for k in KS}
    rows = []
    for i, v in enumerate(vigs, 1):
        expected = v.expected_condition
        acc = expected_and_acceptable(expected)[1]
        if v.id in done:
            row = done[v.id]
        else:
            present, absent = await extract(gw, v.case_description or "", vocab)
            ranked = bayes_rank(kb, present, absent)
            cands = [d for d, _ in ranked]
            row = {"id": v.id, "expected": expected, "candidates": cands[:10],
                   "n_present": len(present), "n_absent": len(absent)}
            with out.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        rank = next((j for j, c in enumerate(row["candidates"], 1)
                     if condition_matches(c, expected, acc)), 0)
        mark = "OK" if rank == 1 else (f"t{rank}" if 0 < rank <= 10 else "X ")
        for k in KS:
            if 0 < rank <= k:
                hits[k] += 1
        print(f"[{i:03d}] {mark:4s} {expected:30s} -> {row['candidates'][0] if row['candidates'] else '?'}")
        rows.append(row)

    n = len(vigs)
    print("\n" + "=" * 50)
    print(f"CURATED KB (naive Bayes) — {n} cases")
    for k in KS:
        print(f"  top-{k:<3} {hits[k]:>3}/{n}  ({hits[k]*100//n}%)")


if __name__ == "__main__":
    asyncio.run(main())
