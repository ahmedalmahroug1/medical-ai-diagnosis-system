"""
run_common_diseases.py
----------------------
مقارنة 4 تكوينات على 10 من أكثر أمراض DDXPlus شيوعاً:
  - gpt-4o-mini  / no-RAG
  - gpt-4o-mini  / PubMed-RAG
  - gpt-4o       / no-RAG
  - gpt-4o       / PubMed-RAG

نفس الحالات من التشغيل السابق (per_pathology=1, seed=0) لكن مع تصفية
الأمراض الشائعة فقط، ونموذجَين مختلفَين للتحقق هل gpt-4o يستفيد من RAG.

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    python run_common_diseases.py
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, ".")

from app.evaluation.benchmarks import load_ddxplus
from app.evaluation.compare import EvalConfig, _build_service
from app.evaluation.harness import EvaluationHarness
from app.evaluation.metrics import Prediction, build_report
from app.evaluation.patient import llm_patient_factory
from app.evaluation.vignettes import Vignette
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from app.persistence.database import Database
from app.persistence.store import ConsultationStore

# ── Config ─────────────────────────────────────────────────────────────────────

DDXPLUS_DIR = os.environ.get("DDXPLUS_DIR", "ddxplus")
JSONL_OUT   = Path("common_diseases_progress.jsonl")
RESULTS_OUT = Path("common_diseases_results.txt")
PATIENT_MODEL = "gpt-4o-mini"

# الأمراض العشرة الأكثر شيوعاً من تشغيلنا السابق (per_pathology=1, seed=0)
COMMON_IDS: frozenset[str] = frozenset({
    "ddxplus-024507",   # URTI
    "ddxplus-026976",   # Viral pharyngitis
    "ddxplus-043004",   # Pneumonia
    "ddxplus-040369",   # Influenza
    "ddxplus-018492",   # Bronchitis
    "ddxplus-007740",   # Acute rhinosinusitis
    "ddxplus-003346",   # GERD
    "ddxplus-011981",   # Allergic sinusitis
    "ddxplus-002501",   # Panic attack
    "ddxplus-038488",   # Stable angina
})

CONFIGS: tuple[EvalConfig, ...] = (
    EvalConfig(name="gpt-4o-mini / no-RAG",    reasoning_model="gpt-4o-mini", fast_model="gpt-4o-mini", use_pubmed=False),
    EvalConfig(name="gpt-4o-mini / PubMed-RAG", reasoning_model="gpt-4o-mini", fast_model="gpt-4o-mini", use_pubmed=True),
    EvalConfig(name="gpt-4o     / no-RAG",    reasoning_model="gpt-4o",     fast_model="gpt-4o-mini", use_pubmed=False),
    EvalConfig(name="gpt-4o     / PubMed-RAG", reasoning_model="gpt-4o",     fast_model="gpt-4o-mini", use_pubmed=True),
)


# ── Progress harness ───────────────────────────────────────────────────────────

class ProgressHarness(EvaluationHarness):
    def __init__(self, *args, config_name: str, total: int, jsonl: Path, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._config_name = config_name
        self._total       = total
        self._jsonl       = jsonl
        self._done = self._correct = self._converged = 0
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
        if pred.converged: self._converged += 1
        if pred.correct:   self._correct  += 1

        marker   = "CORRECT" if pred.correct else ("ESCALATED" if pred.escalated else "WRONG  ")
        expected = pred.expected_condition[:28].ljust(28)
        predicted = (pred.predicted_condition or "-")[:28].ljust(28)
        elapsed  = time.perf_counter() - self._t0

        print(
            f"[{self._done:>3}/{self._total}]  {marker}  "
            f"{expected} -> {predicted}  "
            f"conf={pred.confidence:.2f}  lat={pred.latency_s:.1f}s  "
            f"acc={self._correct}/{self._done}  elapsed={elapsed:.0f}s",
            flush=True,
        )

        row = {"config": self._config_name, "ts": datetime.now().isoformat(),
               **{k: v for k, v in asdict(pred).items()}}
        with self._jsonl.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")


# ── Runner ─────────────────────────────────────────────────────────────────────

async def run_config(
    config: EvalConfig,
    vignettes: tuple[Vignette, ...],
    patient_gw,
) -> tuple[str, object]:
    db = Database(":memory:")
    await db.connect()
    try:
        service = _build_service(db, config)
        store   = ConsultationStore(db)
        harness = ProgressHarness(
            service, store,
            responder_factory=llm_patient_factory(patient_gw),
            config_name=config.name,
            total=len(vignettes),
            jsonl=JSONL_OUT,
        )
        print(f"\n{'='*64}")
        print(f"  CONFIG: {config.name}")
        print(f"  {len(vignettes)} cases | RAG={'ON (PubMed)' if config.use_pubmed else 'OFF'}")
        print(f"{'='*64}")

        t0     = time.perf_counter()
        report = await harness.run(vignettes)
        elapsed = time.perf_counter() - t0

        acc = f"{report.top1_accuracy:.1%}" if report.top1_accuracy == report.top1_accuracy else "n/a"
        print(f"\n  --- DONE: {config.name} ---")
        print(f"  Accuracy : {acc}  ({report.converged}/{report.n} converged)")
        print(f"  ECE      : {report.ece:.3f}")
        print(f"  Brier    : {report.brier:.3f}")
        print(f"  Latency  : {report.mean_latency_s:.1f}s/case  total={elapsed:.0f}s")
        return config.name, report
    finally:
        await db.close()


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")
    os.environ.setdefault("ENABLE_SAFETY_GUARD", "false")  # eval only: measure raw diagnostic accuracy

    ddx = Path(DDXPLUS_DIR)
    if not ddx.exists():
        print(f"ERROR: DDXPlus not found at '{ddx}'", file=sys.stderr)
        sys.exit(1)

    # تحميل كل الحالات ثم تصفية الأمراض الشائعة فقط
    print(f"Loading DDXPlus from {ddx.resolve()} ...")
    all_vignettes = load_ddxplus(ddx, per_pathology=1, seed=0, non_emergent_only=True)
    vignettes = tuple(v for v in all_vignettes if v.id in COMMON_IDS)
    print(f"  {len(vignettes)}/{len(all_vignettes)} vignettes (common diseases only)")
    print(f"  Diseases: {', '.join(sorted(v.expected_condition for v in vignettes))}")
    print(f"  Configs: {len(CONFIGS)}  |  total cases: {len(vignettes) * len(CONFIGS)}")
    print(f"  Checkpointing to: {JSONL_OUT}")
    print(f"  Temperature: {os.environ.get('LLM_TEMPERATURE', '[not set]')}\n")

    # محاكي المريض (مشترك بين كل الـ configs)
    patient_gw = make_gateway(models={ModelTier.FAST: PATIENT_MODEL, ModelTier.REASONING: PATIENT_MODEL})

    results = []
    for config in CONFIGS:
        name, report = await run_config(config, vignettes, patient_gw)
        results.append((name, report))

    # جدول المقارنة النهائي
    from app.evaluation.compare import render_comparison
    table = render_comparison(results)
    print("\n" + "=" * 70)
    print("  FINAL COMPARISON — Common Diseases")
    print("=" * 70)
    print(table)
    print()

    # حفظ النتائج
    with RESULTS_OUT.open("w", encoding="utf-8") as fh:
        fh.write(f"Common Diseases eval — {datetime.now().isoformat()}\n")
        fh.write(f"Diseases: {', '.join(sorted(v.expected_condition for v in vignettes))}\n\n")
        fh.write(table + "\n\n")
        for nm, rep in results:
            fh.write(f"=== {nm} ===\n{rep.render()}\n\n")
    print(f"Full results saved to {RESULTS_OUT}")


if __name__ == "__main__":
    asyncio.run(main())
