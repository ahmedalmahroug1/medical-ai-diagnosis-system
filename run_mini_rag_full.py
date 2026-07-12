"""
run_mini_rag_full.py
--------------------
gpt-4o-mini + PubMed-RAG على كامل DDXPlus (per_pathology=1, ~36 حالة).
يطبع كل حالة فور انتهائها مع التفاصيل الكاملة.

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    python run_mini_rag_full.py
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, ".")
os.environ.setdefault("ENABLE_SAFETY_GUARD", "false")

from app.evaluation.benchmarks import load_ddxplus
from app.evaluation.compare import EvalConfig, _build_service
from app.evaluation.harness import EvaluationHarness
from app.evaluation.patient import llm_patient_factory
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from app.persistence.database import Database
from app.persistence.store import ConsultationStore

DDXPLUS_DIR = os.environ.get("DDXPLUS_DIR", "ddxplus")
OUT_JSONL = Path("mini_rag_full_progress.jsonl")
OUT_TXT   = Path("mini_rag_full_results.txt")

CONFIG = EvalConfig(
    name="gpt-4o-mini / PubMed-RAG",
    reasoning_model="gpt-4o-mini",
    fast_model="gpt-4o-mini",
    use_pubmed=True,
    pubmed_max_results=5,
)
PATIENT_MODEL = "gpt-4o-mini"


def _sep(char="-", n=80): return char * n


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")

    vignettes = load_ddxplus(DDXPLUS_DIR, per_pathology=1, seed=0, non_emergent_only=True)
    total = len(vignettes)
    print(f"Loaded {total} vignettes — gpt-4o-mini + PubMed-RAG")
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    print(_sep("="))

    patient_gw = make_gateway(
        models={ModelTier.FAST: PATIENT_MODEL, ModelTier.REASONING: PATIENT_MODEL}
    )

    correct = 0
    results = []
    t_global = datetime.now()

    for i, v in enumerate(vignettes, 1):
        db = Database(":memory:")
        await db.connect()
        try:
            service = _build_service(db, CONFIG)
            store = ConsultationStore(db)
            harness = EvaluationHarness(
                service, store, responder_factory=llm_patient_factory(patient_gw)
            )
            t0 = datetime.now()
            pred = await harness.run_one(v)
            lat = (datetime.now() - t0).total_seconds()

            if pred.correct:
                correct += 1

            mark = "OK" if pred.correct else "X"
            conf_str = f"{pred.confidence:.0%}" if pred.confidence else "N/A"

            print(f"\n[{i:02d}/{total}] {mark}  {v.expected_condition}")
            print(f"  predicted : {pred.predicted_condition or '(no answer)'}")
            print(f"  confidence: {conf_str}   converged: {pred.converged}   lat: {lat:.1f}s")
            print(f"  accuracy so far: {correct}/{i} = {correct/i:.1%}")

            row = {
                "n": i,
                "id": v.id,
                "expected": v.expected_condition,
                "predicted": pred.predicted_condition,
                "confidence": pred.confidence,
                "correct": pred.correct,
                "converged": pred.converged,
                "latency_s": lat,
            }
            results.append(row)

            with OUT_JSONL.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")

        except Exception as exc:
            print(f"\n[{i:02d}/{total}] ERROR — {v.expected_condition}: {exc}")
            results.append({"n": i, "id": v.id, "expected": v.expected_condition,
                            "error": str(exc), "correct": False})
        finally:
            await db.close()

    elapsed = (datetime.now() - t_global).total_seconds()
    print(f"\n{_sep('=')}")
    print(f"FINAL: {correct}/{total} correct = {correct/total:.1%}   ({elapsed:.0f}s total)")

    # ── Save full table ────────────────────────────────────────────────────────
    lines = [
        f"gpt-4o-mini / PubMed-RAG — DDXPlus full — {datetime.now().isoformat()}",
        f"per_pathology=1, seed=0, temp={os.environ.get('LLM_TEMPERATURE','?')}",
        "",
        f"{'#':>3}  {'Expected':<30} {'Predicted':<35} {'Conf':>5}  {'OK':>4}  {'Lat':>6}",
        _sep(),
    ]
    for r in results:
        if "error" in r:
            lines.append(f"{r['n']:>3}  {r['expected']:<30} {'ERROR':<35} {'N/A':>5}  {'X ':>4}")
        else:
            mark = "OK" if r.get("correct") else "X "
            conf = f"{r['confidence']:.0%}" if r.get("confidence") else "N/A"
            lat  = f"{r['latency_s']:.1f}s" if r.get("latency_s") else "?"
            lines.append(
                f"{r['n']:>3}  {r['expected']:<30} {str(r['predicted'] or ''):<35} "
                f"{conf:>5}  {mark:>4}  {lat:>6}"
            )
    lines += ["", _sep(), f"Accuracy: {correct}/{total} = {correct/total:.1%}"]
    text = "\n".join(lines)
    OUT_TXT.write_text(text, encoding="utf-8")
    print(text)
    print(f"\nSaved to {OUT_TXT}")


if __name__ == "__main__":
    OUT_JSONL.write_text("", encoding="utf-8")
    asyncio.run(main())
