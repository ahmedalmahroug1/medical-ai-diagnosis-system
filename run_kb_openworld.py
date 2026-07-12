"""
run_kb_openworld.py
-------------------
OPEN-WORLD version of run_kb_curated.py. Identical pipeline (LLM extracts present
symptoms from a controlled vocabulary -> present-evidence naive Bayes) but the ranker
must now search the ~158-disease open-world KB (data/kb_openworld.json) instead of only
the 36 DDXPlus answers. Same 108-case eval, so the result is directly comparable to the
closed-36 run (kb_curated_results.jsonl).

The thesis question this answers: does top-1 hold near the closed-36's 49% when the
candidate pool grows ~4-5x? If so, the ranker is discriminating, not multiple-choice
guessing among the answers.

Reuses `extract` (LLM symptom extraction) and `bayes_rank` (present-evidence naive Bayes)
from run_kb_curated unchanged — only the KB/vocab differ.

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python run_kb_openworld.py
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, ".")

from app.evaluation.benchmarks import (
    load_ddxplus, expected_and_acceptable, RED_FLAG_PATHOLOGIES,
)
from app.evaluation.metrics import condition_matches
from app.llm.base import ModelTier
from app.llm.factory import make_gateway

from run_kb_curated import extract, bayes_rank, KS, MODEL

KB_PATH = "data/kb_openworld.json"
OUT = Path("kb_openworld_results.jsonl")


def _load_kb():
    raw = json.load(open(KB_PATH, encoding="utf-8"))
    kb = {}
    for name, d in raw.items():
        if name.startswith("_"):
            continue
        kb[name] = dict(d.get("symptoms", {}))      # positives only
    vocab = sorted({s for sym in kb.values() for s in sym})
    return kb, vocab


def _ddxplus_names() -> list[str]:
    cond = json.load(open("ddxplus/release_conditions.json", encoding="utf-8"))
    return [v.get("condition_name") or k for k, v in cond.items()]


def _is_distractor(name: str, ddx: list[str]) -> bool:
    """A KB disease is a DISTRACTOR if it matches none of the 49 DDXPlus conditions."""
    for c in ddx:
        if condition_matches(name, c, expected_and_acceptable(c)[1]):
            return False
    return True


MAX_PASSES = 8


def _load_done() -> dict:
    done = {}
    if OUT.exists():
        for ln in OUT.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln); done[r["id"]] = r
    return done


async def main() -> None:
    kb, vocab = _load_kb()
    ddx = _ddxplus_names()
    n_distract = sum(1 for n in kb if _is_distractor(n, ddx))
    print(f"Open-world KB: {len(kb)} diseases ({n_distract} distractors), "
          f"{len(vocab)} symptom vocab, naive-Bayes ranker")

    vigs = load_ddxplus("ddxplus", per_pathology=3, seed=0, non_emergent_only=True)
    gw = make_gateway(models={ModelTier.FAST: MODEL, ModelTier.REASONING: MODEL})

    # Multi-pass extraction. A FAILED/empty extraction (network timeout) is NOT
    # persisted — with present-evidence Bayes an empty set ties every disease and
    # defaults to the first KB entry, so persisting it would freeze a transient
    # network failure as a permanent wrong answer. Instead we retry it next pass.
    for p in range(1, MAX_PASSES + 1):
        done = _load_done()
        todo = [v for v in vigs if v.id not in done]
        if not todo:
            break
        print(f"\n--- pass {p}/{MAX_PASSES}: {len(done)}/{len(vigs)} done, "
              f"{len(todo)} remaining ---")
        got = 0
        for v in todo:
            present, absent = await extract(gw, v.case_description or "", vocab)
            if not present:
                continue  # failed/empty -> retry next pass, do not persist
            ranked = bayes_rank(kb, present, absent)
            cands = [d for d, _ in ranked]
            row = {"id": v.id, "expected": v.expected_condition,
                   "candidates": cands[:10], "n_present": len(present)}
            with OUT.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            got += 1
        print(f"    pass {p}: +{got} cases")
        if got == 0:
            print("    no progress this pass (network down?) — stopping early")
            break

    # ── Final scoring from the persisted file ────────────────────────────────
    done = _load_done()
    hits = {k: 0 for k in KS}
    wrong_distractor = 0      # wrong top-1 that is a distractor
    wrong_ddxplus = 0         # wrong top-1 that is another DDXPlus condition
    scored = 0
    for i, v in enumerate(vigs, 1):
        row = done.get(v.id)
        if row is None:
            continue
        scored += 1
        expected = v.expected_condition
        acc = expected_and_acceptable(expected)[1]
        rank = next((j for j, c in enumerate(row["candidates"], 1)
                     if condition_matches(c, expected, acc)), 0)
        for k in KS:
            if 0 < rank <= k:
                hits[k] += 1
        top1 = row["candidates"][0] if row["candidates"] else "?"
        if rank != 1:  # top-1 is wrong — classify what stole the top spot
            if top1 != "?" and _is_distractor(top1, ddx):
                wrong_distractor += 1
            else:
                wrong_ddxplus += 1
        mark = "OK" if rank == 1 else (f"t{rank}" if 0 < rank <= 10 else "X ")
        print(f"[{i:03d}] {mark:4s} {expected:30s} -> {top1}")

    n = scored
    print("\n" + "=" * 56)
    tag = "COMPLETE" if n == len(vigs) else f"PARTIAL — {len(vigs) - n} still pending (re-run to finish)"
    print(f"OPEN-WORLD KB (naive Bayes, {len(kb)} diseases) — {n}/{len(vigs)} cases [{tag}]")
    if n == 0:
        print("  no cases scored (network down all passes)"); return
    for k in KS:
        print(f"  top-{k:<3} {hits[k]:>3}/{n}  ({hits[k]*100//n}%)")
    wrong = n - hits[1]
    print(f"\n  wrong top-1: {wrong}  |  stolen by a DISTRACTOR: {wrong_distractor}  "
          f"|  by another DDXPlus condition: {wrong_ddxplus}")
    print("  (few distractor-steals => the distractors are real competitors the ranker "
          "still beats)")
    print("\nCompare: python rescore_topk.py kb_openworld_results.jsonl kb_curated_results.jsonl")


if __name__ == "__main__":
    asyncio.run(main())
