"""
run_system_eval_v2.py
---------------------
Re-run ONLY the Full-System section of the top-k eval (108 DDXPlus cases,
gpt-4o-mini / no-RAG) after the 2026-06-18 interview & ranking fixes, and compare
top-1/3/5/10 against the pre-fix baseline.

The Direct-LLM sections are untouched by the fixes (they don't use the system), so
we don't re-run them. Writes to a v2 jsonl so the old baseline stays intact.

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python run_system_eval_v2.py
"""
from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

from run_topk_100 import run_full_system, KS  # reuse the exact same machinery
from app.evaluation.benchmarks import load_ddxplus
from app.evaluation.compare import EvalConfig
from app.llm.base import ModelTier
from app.llm.factory import make_gateway

OLD_BASELINE = "topk100_system_gpt-4o-mini_no-rag.jsonl"   # pre-fix run
DDXPLUS_DIR = "ddxplus"


def _topk(rows, k):
    return sum(1 for r in rows if r.get(f"top{k}"))


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")

    vignettes = load_ddxplus(DDXPLUS_DIR, per_pathology=3, seed=0, non_emergent_only=True)
    total = len(vignettes)
    print(f"Loaded {total} vignettes (per_pathology=3, non-emergent)\n")

    patient_gw = make_gateway(
        models={ModelTier.FAST: "gpt-4o-mini", ModelTier.REASONING: "gpt-4o-mini"}
    )

    # name -> output file "topk100_system_gpt-4o-mini_no-ragv2.jsonl" (distinct from baseline)
    cfg = EvalConfig(
        name="gpt-4o-mini / no-RAG v2",
        reasoning_model="gpt-4o-mini",
        fast_model="gpt-4o-mini",
        use_pubmed=False,
    )
    result = await run_full_system(vignettes, cfg, patient_gw)

    # ── Compare to the pre-fix baseline ──────────────────────────────────────────
    new_rows = result["rows"]
    n = result["total"]
    lines = ["", "=" * 72,
             "FULL SYSTEM top-k — POST-FIX (v2) vs PRE-FIX baseline",
             f"gpt-4o-mini / no-RAG, {n} DDXPlus cases", "=" * 72,
             f"{'Metric':<8} {'pre-fix':>16} {'post-fix (v2)':>18} {'delta':>8}"]

    old_path = Path(OLD_BASELINE)
    old_rows = []
    if old_path.exists():
        old_rows = [json.loads(l) for l in old_path.read_text().splitlines() if l.strip()]
    on = len(old_rows) or 1

    for k in KS:
        new_h = _topk(new_rows, k)
        if old_rows:
            old_h = _topk(old_rows, k)
            delta = (new_h * 100 // n) - (old_h * 100 // on)
            sign = "+" if delta >= 0 else ""
            lines.append(f"top-{k:<4} {old_h:>3}/{on} ({old_h*100//on:>3}%)   "
                         f"{new_h:>3}/{n} ({new_h*100//n:>3}%)   {sign}{delta}pp")
        else:
            new_h = _topk(new_rows, k)
            lines.append(f"top-{k:<4} {'(no baseline)':>16}   {new_h:>3}/{n} ({new_h*100//n:>3}%)")

    text = "\n".join(lines)
    print(text)
    Path("topk100_system_v2_results.txt").write_text(text + "\n", encoding="utf-8")
    print("\nSaved to topk100_system_v2_results.txt")


if __name__ == "__main__":
    asyncio.run(main())
