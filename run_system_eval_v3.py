"""
run_system_eval_v3.py
---------------------
Full-System top-k eval (108 DDXPlus cases, gpt-4o-mini / no-RAG) after the
STRENGTHENED early-enumeration question ("What symptoms have you noticed? Tell me
everything"). Writes to a v3 jsonl so v2 and the pre-fix baseline stay intact.

Compare afterward with:  python rescore_topk.py topk100_system_gpt-4o-mini_no-ragv3.jsonl \
                                                  topk100_system_gpt-4o-mini_no-ragv2.jsonl

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python run_system_eval_v3.py
"""
from __future__ import annotations

import asyncio
import logging

from run_topk_100 import run_full_system, KS
from app.evaluation.benchmarks import load_ddxplus
from app.evaluation.compare import EvalConfig
from app.llm.base import ModelTier
from app.llm.factory import make_gateway

DDXPLUS_DIR = "ddxplus"


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")

    vignettes = load_ddxplus(DDXPLUS_DIR, per_pathology=3, seed=0, non_emergent_only=True)
    print(f"Loaded {len(vignettes)} vignettes (per_pathology=3, non-emergent)\n")

    patient_gw = make_gateway(
        models={ModelTier.FAST: "gpt-4o-mini", ModelTier.REASONING: "gpt-4o-mini"}
    )
    cfg = EvalConfig(
        name="gpt-4o-mini / no-RAG v3",   # -> topk100_system_gpt-4o-mini_no-ragv3.jsonl
        reasoning_model="gpt-4o-mini",
        fast_model="gpt-4o-mini",
        use_pubmed=False,
    )
    result = await run_full_system(vignettes, cfg, patient_gw)

    n = result["total"]
    h = result["hits"]
    print("\n" + "=" * 56)
    print(f"FULL SYSTEM v3 (strengthened enumeration) — {n} cases")
    print("=" * 56)
    for k in KS:
        print(f"  top-{k:<3} {h[k]:>3}/{n}  ({h[k]*100//n}%)")
    print("\n(Re-score with the current synonym table via rescore_topk.py for honest top-k.)")


if __name__ == "__main__":
    asyncio.run(main())
