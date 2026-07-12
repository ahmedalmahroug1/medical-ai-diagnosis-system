"""
run_kb_pilot.py
---------------
FEASIBILITY PILOT for the 775-disease symptom KB (data/diseases/*.json).

Question it answers BEFORE we invest in cleaning 775 files: does ranking diseases
by weighted symptom-overlap against this KB put the true DDXPlus condition in the
top-k? If even a clean implementation gives ~no signal, the bottleneck is
matching/coverage and cleaning the probabilities won't save it.

Method (LLM-free, deterministic — isolates the KB's own signal):
  1. Load the KB: {disease_name: {symptom_key: prob}}.
  2. For each DDXPlus case, take the patient's AFFIRMED symptoms (the "...? Yes"
     answers in case_description), tokenized.
  3. Score every one of the 775 diseases:  Σ over its symptoms of prob, when the
     symptom's significant tokens overlap the patient's tokens (ratio >= THRESH).
  4. Rank all 775; a hit@k = the KB disease matching the true condition is in top-k.

Reports top-k over (a) ALL cases and (b) only COVERABLE cases (true condition exists
in the KB) — the fair upper bound for this KB.

    set PYTHONUTF8=1
    python run_kb_pilot.py
"""
from __future__ import annotations

import glob
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, ".")

from app.evaluation.benchmarks import load_ddxplus, expected_and_acceptable
from app.evaluation.metrics import condition_matches

KS = (1, 3, 5, 10)
THRESH = 0.6            # fraction of a symptom key's significant tokens that must appear
_STOP = {"of", "the", "a", "to", "in", "or", "and", "with", "related", "your", "you",
         "for", "is", "are", "do", "feel", "have", "an", "on", "at", "by"}


def _load_kb() -> dict[str, dict[str, float]]:
    kb = {}
    for f in glob.glob("data/diseases/*.json"):
        d = json.load(open(f, encoding="utf-8"))
        s = d.get("symptoms", {})
        if isinstance(s, dict) and s:
            kb[d.get("name", Path(f).stem.replace("_", " "))] = {
                k: float(v) for k, v in s.items() if isinstance(v, (int, float))
            }
    return kb


def _key_tokens(key: str) -> list[str]:
    return [t for t in re.split(r"[_\s]+", key.lower()) if t not in _STOP and len(t) > 2]


def _naturalize_present(text: str) -> set[str]:
    """Tokens from the patient's AFFIRMED symptoms only (the '...? Yes' answers,
    plus any free 'Characterize/Where' answers that follow a Yes)."""
    present_chunks = []
    for m in re.finditer(r"([^.?!]*\?)\s*([^.?!]+)", text):
        q, ans = m.group(1), m.group(2).strip().lower()
        if ans.startswith(("yes", "y ")) or ans in ("yes",):
            present_chunks.append(q)
        elif not ans.startswith(("no", "n ", "nowhere", "unknown")):
            # a descriptive answer (e.g. "burning", "upper chest") — keep both Q & A
            present_chunks.append(q + " " + ans)
    toks = set()
    for c in " ".join(present_chunks).lower().split():
        w = re.sub(r"[^a-z]", "", c)
        if len(w) > 2 and w not in _STOP:
            toks.add(w)
    return toks


def _symptom_matches(key: str, patient_tokens: set[str]) -> bool:
    kt = _key_tokens(key)
    if not kt:
        return False
    hit = sum(1 for t in kt if t in patient_tokens)
    return hit / len(kt) >= THRESH


def _score_diseases(kb, patient_tokens) -> list[tuple[str, float]]:
    scored = []
    for disease, sym in kb.items():
        s = sum(p for k, p in sym.items() if _symptom_matches(k, patient_tokens))
        if s > 0:
            scored.append((disease, s))
    scored.sort(key=lambda x: -x[1])
    return scored


def _true_in_kb(expected: str, acceptable, kb_names) -> bool:
    return any(condition_matches(n, expected, acceptable) for n in kb_names)


def _rank_of_true(ranked, expected, acceptable) -> int:
    for i, (name, _) in enumerate(ranked, 1):
        if condition_matches(name, expected, acceptable):
            return i
    return 0


def main() -> None:
    kb = _load_kb()
    kb_names = list(kb)
    print(f"KB: {len(kb)} diseases, ranking by weighted symptom-overlap (thresh={THRESH})")

    vigs = load_ddxplus("ddxplus", per_pathology=3, seed=0, non_emergent_only=True)
    hits = {k: 0 for k in KS}
    cov_hits = {k: 0 for k in KS}
    coverable = 0
    misses = []
    for v in vigs:
        expected = v.expected_condition
        acceptable = expected_and_acceptable(expected)[1]
        is_cov = _true_in_kb(expected, acceptable, kb_names)
        coverable += is_cov
        ptoks = _naturalize_present(v.case_description or "")
        ranked = _score_diseases(kb, ptoks)
        r = _rank_of_true(ranked, expected, acceptable)
        for k in KS:
            if 0 < r <= k:
                hits[k] += 1
                if is_cov:
                    cov_hits[k] += 1
        if is_cov and not (0 < r <= 10):
            top = ranked[0][0] if ranked else "?"
            misses.append((expected, top, r))

    n = len(vigs)
    print(f"\nALL {n} cases:")
    for k in KS:
        print(f"  top-{k:<3} {hits[k]:>3}/{n}  ({hits[k]*100//n}%)")
    cn = coverable or 1
    print(f"\nCOVERABLE {coverable} cases (true condition exists in KB — fair upper bound):")
    for k in KS:
        print(f"  top-{k:<3} {cov_hits[k]:>3}/{coverable}  ({cov_hits[k]*100//cn}%)")
    print(f"\nCoverable misses (true in KB but not top-10) — {len(misses)}:")
    for expected, top, r in misses[:15]:
        print(f"  {expected:30s} -> top1={top}  (true at rank {r or '>all'})")


if __name__ == "__main__":
    main()
