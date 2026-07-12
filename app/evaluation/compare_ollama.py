"""
app/evaluation/compare_ollama.py
--------------------------------
Compare LOCAL Ollama models on the diagnostic evaluation and print the grid, so the
best local model for the REASONING tier can be chosen from real numbers rather than
guessed from parameter count.

Run (PowerShell):
    $env:LLM_PROVIDER="ollama"; $env:LLM_TEMPERATURE="0"
    $env:LLM_TIMEOUT_S="180"; $env:MILESTONE_NODE_TIMEOUT_S="200"
    python -m app.evaluation.compare_ollama

Method: the REASONING model (which does the interview + milestone diagnosis) is the
ONLY variable. The FAST tier (guard/classifier) and the simulated patient are held
fixed to one small model, so any difference is attributable to the candidate, not the
rest of the system. RAG is off — this isolates model quality, not retrieval.

Env knobs:
    OLLAMA_COMPARE_MODELS   comma-separated reasoning candidates (default below)
    OLLAMA_COMPARE_FAST     FAST-tier + patient model, held fixed (default llama3.2:3b)
    OLLAMA_COMPARE_N        number of sample vignettes to run (default: all)

CAVEAT: these numbers are over the N=3 author-written SAMPLE_VIGNETTES — enough to
pick a working local model and read convergence/latency, NOT a defensible accuracy
claim. Use DDXPlus via compare.py for citable figures.
"""

from __future__ import annotations

import asyncio
import logging
import os

from app.config import settings
from app.evaluation.compare import EvalConfig, render_comparison, run_config
from app.evaluation.vignettes import SAMPLE_VIGNETTES
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from app.llm.ollama_gateway import list_ollama_models

logger = logging.getLogger(__name__)

# Reasoning-tier contenders, fast→slow. The qwen3 family "thinks" (3-4x slower per
# call even under JSON mode), so qwen3:14b is impractical for a ~20-call consultation;
# qwen3:8b is included as the strongest-but-slow option. Override via env.
_DEFAULT_CANDIDATES = ("phi4-mini:latest", "llama3.1:8b", "gemma3:12b", "qwen3:8b")


def _installed_names() -> set[str]:
    return {m.name for m in list_ollama_models(settings.OLLAMA_HOST)}


def _candidates(installed: set[str]) -> list[str]:
    raw = os.environ.get("OLLAMA_COMPARE_MODELS")
    wanted = [m.strip() for m in raw.split(",") if m.strip()] if raw else list(_DEFAULT_CANDIDATES)
    keep = [m for m in wanted if m in installed]
    skip = [m for m in wanted if m not in installed]
    if skip:
        logger.warning("Skipping not-installed candidate(s): %s", ", ".join(skip))
    return keep


async def main() -> None:
    logging.basicConfig(level=logging.WARNING)
    if settings.LLM_PROVIDER != "ollama":
        raise SystemExit("Set LLM_PROVIDER=ollama before running this comparison.")

    installed = _installed_names()
    if not installed:
        raise SystemExit("No Ollama models found (is the daemon running?).")

    fast = os.environ.get("OLLAMA_COMPARE_FAST", "llama3.2:3b")
    if fast not in installed:
        raise SystemExit(f"FAST/patient model {fast!r} is not installed; set OLLAMA_COMPARE_FAST.")

    candidates = _candidates(installed)
    if not candidates:
        raise SystemExit("No installed candidate models to compare. Set OLLAMA_COMPARE_MODELS.")

    n = os.environ.get("OLLAMA_COMPARE_N")
    vignettes = SAMPLE_VIGNETTES[: int(n)] if n else SAMPLE_VIGNETTES

    # One fixed simulated patient for every config → the comparison is fair.
    patient_gateway = make_gateway(models={ModelTier.FAST: fast, ModelTier.REASONING: fast})

    logger.warning(
        "Comparing %s over %d vignette(s); FAST/patient=%s, temp=%s, node_timeout=%ss",
        candidates, len(vignettes), fast, settings.LLM_TEMPERATURE,
        settings.MILESTONE_NODE_TIMEOUT_S,
    )

    # Run configs one at a time, printing each result as it lands. This is resilient
    # to a slow/flaky local model: one config failing (or being killed) does not abort
    # the others or lose the results already gathered.
    results: list[tuple[str, object]] = []
    for model in candidates:
        cfg = EvalConfig(name=model, reasoning_model=model, fast_model=fast)
        logger.warning("=== running %s ===", model)
        try:
            report = await run_config(cfg, vignettes, patient_gateway=patient_gateway)
        except Exception as exc:  # noqa: BLE001 - isolate one model's failure
            logger.warning("Model %s failed: %s: %s", model, type(exc).__name__, exc)
            print(f"\n!!! {model} FAILED: {type(exc).__name__}: {exc}", flush=True)
            continue
        results.append((model, report))
        print(f"\n=== {model} ===")
        print(report.render())
        print("\nLeaderboard so far:")
        print(render_comparison(results), flush=True)

    print("\n\n================ FINAL ================")
    print(render_comparison(results) if results else "No models completed.", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
