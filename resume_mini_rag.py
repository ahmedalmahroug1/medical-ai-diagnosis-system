"""
Resume mini RAG from case 27-36.
"""
import asyncio, json, logging, os, sys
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

CONFIG = EvalConfig(name="gpt-4o-mini / PubMed-RAG", reasoning_model="gpt-4o-mini",
                    fast_model="gpt-4o-mini", use_pubmed=True, pubmed_max_results=5)

async def main():
    logging.basicConfig(level=logging.WARNING)
    vignettes = load_ddxplus("ddxplus", per_pathology=1, seed=0, non_emergent_only=True)

    # Load existing results
    results = []
    with open("mini_rag_full_progress.jsonl") as f:
        for line in f:
            results.append(json.loads(line))

    last_n = results[-1]["n"]
    print(f"Resuming from case {last_n+1} (completed: {last_n}/36)\n")

    correct = sum(1 for r in results if r.get("correct"))
    patient_gw = make_gateway(models={ModelTier.FAST: "gpt-4o-mini", ModelTier.REASONING: "gpt-4o-mini"})

    for i, v in enumerate(vignettes[last_n:], start=last_n+1):
        db = Database(":memory:")
        await db.connect()
        try:
            service = _build_service(db, CONFIG)
            store = ConsultationStore(db)
            harness = EvaluationHarness(service, store, responder_factory=llm_patient_factory(patient_gw))
            t0 = datetime.now()
            pred = await harness.run_one(v)
            lat = (datetime.now() - t0).total_seconds()

            if pred.correct:
                correct += 1

            mark = "OK" if pred.correct else "X "
            print(f"[{i:02d}/36] {mark}  {v.expected_condition}")
            print(f"  predicted : {pred.predicted_condition or '(no answer)'}")
            print(f"  confidence: {f'{pred.confidence:.0%}' if pred.confidence else 'N/A'}   lat: {lat:.1f}s")
            print(f"  accuracy so far: {correct}/{i} = {correct/i:.1%}\n")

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
            with open("mini_rag_full_progress.jsonl", "a") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        except Exception as exc:
            print(f"[{i:02d}/36] ERROR — {v.expected_condition}: {exc}\n")
        finally:
            await db.close()

    print(f"DONE: {correct}/36 = {correct/36:.1%}")

if __name__ == "__main__":
    asyncio.run(main())
