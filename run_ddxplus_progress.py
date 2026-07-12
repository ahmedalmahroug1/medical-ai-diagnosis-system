"""
run_ddxplus_progress.py
-----------------------
DDXPlus evaluation with LIVE PER-CASE output so you can watch it run.

Shows after every case:
  [  3/105]  CORRECT   Influenza → Influenza          conf=0.82  lat=18.4s  acc=2/3

Run:
  set OPENAI_API_KEY=...
  set LLM_TEMPERATURE=0
  python run_ddxplus_progress.py

Intermediate results are appended to ddxplus_progress.jsonl so you can
inspect partial runs or resume analysis even if the job is interrupted.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

sys.path.insert(0, ".")

from app.evaluation.benchmarks import load_ddxplus
from app.evaluation.compare import EvalConfig, _build_service
from app.evaluation.harness import EvaluationHarness
from app.evaluation.metrics import Prediction, build_report
from app.evaluation.patient import llm_patient_factory
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from app.persistence.database import Database
from app.persistence.store import ConsultationStore
from app.evaluation.vignettes import Vignette


# ── Config ────────────────────────────────────────────────────────────────────

DDXPLUS_DIR = os.environ.get("DDXPLUS_DIR", "ddxplus")
PER_PATHOLOGY = int(os.environ.get("DDXPLUS_PER_PATHOLOGY", "3"))
SEED = int(os.environ.get("DDXPLUS_SEED", "0"))
PATIENT_MODEL = "gpt-4o-mini"
JSONL_OUT = Path("ddxplus_progress.jsonl")

CONFIGS: tuple[EvalConfig, ...] = (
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


# ── Progress-aware harness ────────────────────────────────────────────────────

class ProgressHarness(EvaluationHarness):
    """Wraps run_one() with per-case console output and JSONL checkpointing."""

    def __init__(self, *args, config_name: str, total: int, jsonl: Path, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._config_name = config_name
        self._total = total
        self._jsonl = jsonl
        self._done = 0
        self._correct = 0
        self._converged = 0
        self._t0 = time.perf_counter()

    async def run(self, vignettes: tuple[Vignette, ...], *, n_bins: int = 5):
        predictions: list[Prediction] = []
        for v in vignettes:
            pred = await self.run_one(v)
            predictions.append(pred)
            self._report(pred)
        return build_report(predictions, n_bins=n_bins)

    def _report(self, pred: Prediction) -> None:
        self._done += 1
        if pred.converged:
            self._converged += 1
        if pred.correct:
            self._correct += 1

        marker = "CORRECT" if pred.correct else ("ESCALATED" if pred.escalated else "WRONG  ")
        expected = pred.expected_condition[:28].ljust(28)
        predicted = (pred.predicted_condition or "—")[:28].ljust(28)
        acc_str = f"{self._correct}/{self._done}"
        elapsed = time.perf_counter() - self._t0

        line = (
            f"[{self._done:>4}/{self._total}]  {marker}  "
            f"{expected} -> {predicted}  "
            f"conf={pred.confidence:.2f}  lat={pred.latency_s:.1f}s  "
            f"acc={acc_str}  elapsed={elapsed:.0f}s"
        )
        print(line, flush=True)

        # Checkpoint to JSONL
        row = {
            "config": self._config_name,
            "ts": datetime.now().isoformat(),
            **{k: v for k, v in asdict(pred).items()},
        }
        with self._jsonl.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")


# ── Render helpers ────────────────────────────────────────────────────────────

def _render_table(results: list[tuple[str, object]]) -> str:
    from app.evaluation.compare import render_comparison
    return render_comparison(results)


def _bar(correct: int, total: int, width: int = 30) -> str:
    if not total:
        return "[]"
    filled = int(width * correct / total)
    return f"[{'#' * filled}{'.' * (width - filled)}] {correct}/{total}"


# ── Main ──────────────────────────────────────────────────────────────────────

async def run_config_with_progress(
    config: EvalConfig,
    vignettes: tuple[Vignette, ...],
    patient_gateway,
) -> tuple[str, object]:
    db = Database(":memory:")
    await db.connect()
    try:
        service = _build_service(db, config)
        store = ConsultationStore(db)
        factory = llm_patient_factory(patient_gateway)
        harness = ProgressHarness(
            service, store,
            responder_factory=factory,
            config_name=config.name,
            total=len(vignettes),
            jsonl=JSONL_OUT,
        )

        bar_width = 60
        print(f"\n{'='*bar_width}")
        print(f"  CONFIG: {config.name}")
        print(f"  {len(vignettes)} vignettes | RAG={'ON (PubMed)' if config.use_pubmed else 'OFF'}")
        print(f"{'='*bar_width}")

        t0 = time.perf_counter()
        report = await harness.run(vignettes)
        elapsed = time.perf_counter() - t0

        acc_pct = f"{report.top1_accuracy:.1%}" if report.top1_accuracy == report.top1_accuracy else "n/a"
        print(f"\n  --- DONE: {config.name} ---")
        print(f"  Accuracy : {acc_pct}  ({report.converged}/{report.n} converged)")
        print(f"  ECE      : {report.ece:.3f}")
        print(f"  Brier    : {report.brier:.3f}")
        print(f"  Latency  : {report.mean_latency_s:.1f}s/case  total={elapsed:.0f}s")
        print()

        return config.name, report
    finally:
        await db.close()


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")

    # ── Load vignettes ────────────────────────────────────────────────────────
    ddx = Path(DDXPLUS_DIR)
    if not ddx.exists():
        print(f"ERROR: DDXPlus not found at '{ddx}'. Run: python download_ddxplus.py", file=sys.stderr)
        sys.exit(1)

    print(f"Loading DDXPlus from {ddx.resolve()} ...")
    vignettes = load_ddxplus(ddx, per_pathology=PER_PATHOLOGY, seed=SEED, non_emergent_only=True)
    total = len(vignettes)
    print(f"  {total} vignettes ({PER_PATHOLOGY}/pathology, non-emergent only)")
    print(f"  Configs: {len(CONFIGS)}  |  total cases: {total * len(CONFIGS)}")
    print(f"  Checkpointing to: {JSONL_OUT}")
    print(f"  Temperature: {os.environ.get('LLM_TEMPERATURE', '[not set — set LLM_TEMPERATURE=0]')}")

    # ── Patient simulator (shared, frozen) ────────────────────────────────────
    patient_gw = make_gateway(
        models={ModelTier.FAST: PATIENT_MODEL, ModelTier.REASONING: PATIENT_MODEL}
    )

    # ── Run configs sequentially ───────────────────────────────────────────────
    results = []
    for config in CONFIGS:
        name, report = await run_config_with_progress(config, vignettes, patient_gw)
        results.append((name, report))

    # ── Final summary table ────────────────────────────────────────────────────
    print("\n" + "=" * 70)
    print("  FINAL RESULTS")
    print("=" * 70)
    print(_render_table(results))
    print()

    # Save full results
    out = Path("ddxplus_mini_results.txt")
    from app.evaluation.compare import render_comparison
    with out.open("w", encoding="utf-8") as fh:
        fh.write(f"DDXPlus eval — gpt-4o-mini — {datetime.now().isoformat()}\n")
        fh.write(f"per_pathology={PER_PATHOLOGY}, seed={SEED}\n\n")
        fh.write(render_comparison(results) + "\n\n")
        for nm, rep in results:
            fh.write(f"=== {nm} ===\n{rep.render()}\n\n")
    print(f"Full results saved to {out}")


if __name__ == "__main__":
    asyncio.run(main())
