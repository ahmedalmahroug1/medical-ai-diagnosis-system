"""
run_ddxplus_mini.py
-------------------
DDXPlus evaluation — gpt-4o-mini only, RAG off vs RAG on.
This is the citable Results-chapter run: temp=0, per_pathology cases per label,
stratified sample, label-blind patient simulator (also gpt-4o-mini).

Pre-requisites:
  1. python download_ddxplus.py        (downloads dataset to ./ddxplus/)
  2. set OPENAI_API_KEY=...
  3. set LLM_TEMPERATURE=0             (reproducibility)

Run:
  python run_ddxplus_mini.py

Cost estimate (gpt-4o-mini, per_pathology=3, ~35 non-emergent pathologies):
  ~105 vignettes × 2 configs × ~20 LLM calls ≈ 4,200 calls
  ≈ $0.50–1.50 total (patient sim + system under test)
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, ".")

from app.evaluation.compare import EvalConfig, compare, render_comparison
from app.evaluation.benchmarks import load_ddxplus
from app.llm.base import ModelTier
from app.llm.factory import make_gateway


# ── Config ────────────────────────────────────────────────────────────────────

DDXPLUS_DIR = os.environ.get("DDXPLUS_DIR", "ddxplus")
PER_PATHOLOGY = int(os.environ.get("DDXPLUS_PER_PATHOLOGY", "3"))
SEED = int(os.environ.get("DDXPLUS_SEED", "0"))

MINI_CONFIGS: tuple[EvalConfig, ...] = (
    EvalConfig(
        name="gpt-4o-mini / no-RAG",
        reasoning_model="gpt-4o-mini",
        fast_model="gpt-4o-mini",
        use_pubmed=False,
    ),
    EvalConfig(
        name="gpt-4o-mini / PubMed-RAG",
        reasoning_model="gpt-4o-mini",
        fast_model="gpt-4o-mini",
        use_pubmed=True,
        pubmed_max_results=5,
    ),
)

PATIENT_MODEL = "gpt-4o-mini"


async def main() -> None:
    logging.basicConfig(
        level=logging.WARNING,
        format="%(levelname)s:%(name)s: %(message)s",
    )

    # ── Dataset ───────────────────────────────────────────────────────────────
    ddxplus_path = Path(DDXPLUS_DIR)
    if not ddxplus_path.exists():
        print(
            f"ERROR: DDXPlus directory not found at '{ddxplus_path}'.\n"
            f"Run:  python download_ddxplus.py\n"
            f"Or:   set DDXPLUS_DIR=<path to ddxplus release folder>",
            file=sys.stderr,
        )
        sys.exit(1)

    print(f"Loading DDXPlus from {ddxplus_path.resolve()} ...")
    vignettes = load_ddxplus(
        ddxplus_path,
        per_pathology=PER_PATHOLOGY,
        seed=SEED,
        non_emergent_only=True,
    )
    print(f"  {len(vignettes)} vignettes ({PER_PATHOLOGY}/pathology, non-emergent only)")

    est_calls = len(vignettes) * len(MINI_CONFIGS) * 20
    print(
        f"  Configs: {len(MINI_CONFIGS)}  |  est. LLM calls: ~{est_calls}\n"
        f"  Temperature: {os.environ.get('LLM_TEMPERATURE', '[not set — set LLM_TEMPERATURE=0 for reproducibility]')}\n"
    )

    # ── Patient simulator (held FIXED across all configs) ─────────────────────
    patient_gateway = make_gateway(
        models={ModelTier.FAST: PATIENT_MODEL, ModelTier.REASONING: PATIENT_MODEL}
    )

    # ── Run ───────────────────────────────────────────────────────────────────
    t0 = datetime.now()
    results = await compare(MINI_CONFIGS, vignettes, patient_gateway=patient_gateway)
    elapsed = (datetime.now() - t0).total_seconds()

    # ── Output ────────────────────────────────────────────────────────────────
    print(f"\n{'='*60}")
    print(f"  DDXPlus eval — gpt-4o-mini  ({elapsed:.0f}s)")
    print(f"{'='*60}\n")
    print(render_comparison(results))
    print()

    for name, report in results:
        print(f"=== {name} ===")
        print(report.render())
        print()

    # Save to file for the thesis
    out = Path("ddxplus_mini_results.txt")
    with out.open("w", encoding="utf-8") as fh:
        fh.write(f"DDXPlus eval — gpt-4o-mini — {datetime.now().isoformat()}\n")
        fh.write(f"per_pathology={PER_PATHOLOGY}, seed={SEED}, temp={os.environ.get('LLM_TEMPERATURE','?')}\n\n")
        fh.write(render_comparison(results) + "\n\n")
        for name, report in results:
            fh.write(f"=== {name} ===\n")
            fh.write(report.render() + "\n\n")
    print(f"Results saved to {out}")


if __name__ == "__main__":
    asyncio.run(main())
