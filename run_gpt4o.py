"""Quick one-off: run gpt-4o on 5 vignettes, safety off."""
import asyncio
import logging
import sys

logging.basicConfig(level=logging.WARNING)
sys.path.insert(0, ".")

from app.evaluation.compare import EvalConfig, render_comparison, run_config
from app.evaluation.vignettes import SAMPLE_VIGNETTES
from app.llm.base import ModelTier
from app.llm.factory import make_gateway


async def main() -> None:
    vignettes = SAMPLE_VIGNETTES[:5]
    cfg = EvalConfig(name="gpt-4o / no-RAG", reasoning_model="gpt-4o")
    patient_gw = make_gateway(
        models={ModelTier.FAST: "gpt-4o-mini", ModelTier.REASONING: "gpt-4o-mini"}
    )
    print(f"Running gpt-4o on {len(vignettes)} vignettes...", flush=True)
    report = await run_config(cfg, vignettes, patient_gateway=patient_gw)
    print("\n=== gpt-4o / no-RAG ===")
    print(report.render())
    print(render_comparison([("gpt-4o / no-RAG", report)]))


asyncio.run(main())
