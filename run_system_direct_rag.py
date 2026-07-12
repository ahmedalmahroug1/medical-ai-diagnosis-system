"""
run_system_direct_rag.py
------------------------
Same as run_system_direct.py (open-book, no interview) BUT with RAG (PubMed)
enabled — so we can isolate the pure RAG effect on the milestone:

    System DIRECT no-RAG  -> run_system_direct.py   -> topk100_system_direct.jsonl
    System DIRECT + RAG   -> this script             -> topk100_system_direct_rag.jsonl

Compare afterward:
    python rescore_topk.py topk100_system_direct_rag.jsonl topk100_system_direct.jsonl

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python run_system_direct_rag.py
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, ".")
os.environ.setdefault("ENABLE_SAFETY_GUARD", "false")

from app.config import settings
from app.core.enums import DiagnosticPhase
from app.evaluation.benchmarks import load_ddxplus, expected_and_acceptable
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from app.orchestration.service import ConsultationService
from app.paths.diagnosis import DiagnosisPath, Milestone
from app.paths.diagnosis.pubmed import PubMedRetriever
from app.paths.treatment import TreatmentPath
from app.persistence.database import Database
from app.persistence.store import ConsultationStore
from app.routing import LLMClassifier, Router
from app.safety.guard import SafetyGuard

from run_topk_100 import _ranked_system, topk_hit, KS
from run_system_direct import _full_symptom_message

DDXPLUS_DIR = os.environ.get("DDXPLUS_DIR", "ddxplus")
MODEL = "gpt-4o-mini"
PUBMED_MAX = 5


def _build_service(db, gateway):
    store = ConsultationStore(db)
    guard = SafetyGuard(gateway)
    router = Router(LLMClassifier(gateway))
    retrievers = [PubMedRetriever(max_results=PUBMED_MAX)]
    milestone = Milestone(gateway, retrievers=retrievers,
                          node_timeout_s=settings.MILESTONE_NODE_TIMEOUT_S)
    router.register(DiagnosisPath(gateway, milestone=milestone, max_interview_iterations=1))
    router.register(TreatmentPath(gateway))
    return ConsultationService(store=store, guard=guard, router=router)


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")

    vigs = load_ddxplus(DDXPLUS_DIR, per_pathology=3, seed=0, non_emergent_only=True)
    total = len(vigs)
    out = Path("topk100_system_direct_rag.jsonl")

    # Resume support
    done_ids: set[str] = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    done_ids.add(json.loads(line)["id"])
                except Exception:  # noqa: BLE001
                    pass
    if done_ids:
        print(f"Resuming — {len(done_ids)} cases already done, skipping them.")

    gateway = make_gateway(models={ModelTier.FAST: MODEL, ModelTier.REASONING: MODEL})

    print(f"Full System DIRECT + RAG (open-book, PubMed enabled) — {total} cases, {MODEL}")
    print("=" * 78)

    hits = {k: 0 for k in KS}
    n_done = 0
    for i, v in enumerate(vigs, 1):
        expected = v.expected_condition
        acc = expected_and_acceptable(expected)[1]
        if v.id in done_ids:
            # restore hit counts from file for running total
            n_done += 1
            continue
        db = Database(":memory:")
        await db.connect()
        try:
            service = _build_service(db, gateway)
            store = ConsultationStore(db)
            state = await service.start()
            sid = state.session.session_id
            st = await store.load(sid)
            if st is not None:
                st.patient.age = v.age
                st.patient.sex = v.sex
                st.patient.chronic_conditions = list(v.chronic_conditions)
                await store.patients.save(st.patient)

            t0 = time.perf_counter()
            outcome = await service.send(session_id=sid, message=_full_symptom_message(v))
            guard_ct = 0
            while outcome.phase is not DiagnosticPhase.COMPLETE and not outcome.escalated and guard_ct < 3:
                outcome = await service.send(session_id=sid, message="That's all I can tell you.")
                guard_ct += 1
            lat = time.perf_counter() - t0

            final = await store.load(sid)
            working = final.visit.working_diagnosis if final else None
            candidates = _ranked_system(working)
            row = {"n": i, "id": v.id, "expected": expected,
                   "candidates": candidates[:10], "latency_s": round(lat, 1),
                   "converged": working is not None}
            for k in KS:
                row[f"top{k}"] = topk_hit(candidates, expected, acc, k) > 0
                if row[f"top{k}"]:
                    hits[k] += 1
            n_done += 1
            mark = "OK" if row["top1"] else ("t3" if row["top3"] else
                   ("t5" if row["top5"] else ("t10" if row["top10"] else "X ")))
            sofar = f"t1={hits[1]}/{n_done} ({hits[1]*100//n_done}%) t5={hits[5]}/{n_done} ({hits[5]*100//n_done}%)"
            print(f"[{i:03d}/{total}] {mark} {expected:30s} -> "
                  f"{candidates[0] if candidates else '?'}  | {sofar}")
        except Exception as e:  # noqa: BLE001
            print(f"[{i:03d}/{total}] ERR {expected}: {e}")
            row = {"n": i, "id": v.id, "expected": expected, "error": str(e)[:160]}
            for k in KS:
                row[f"top{k}"] = False
        finally:
            await db.close()

        with out.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    print("\n" + "=" * 78)
    print(f"FULL SYSTEM DIRECT + RAG — {total} cases")
    for k in KS:
        print(f"  top-{k:<3} {hits[k]:>3}/{total}  ({hits[k]*100//total}%)")
    print("\nSaved topk100_system_direct_rag.jsonl")
    print("Compare: python rescore_topk.py topk100_system_direct_rag.jsonl topk100_system_direct.jsonl")


if __name__ == "__main__":
    asyncio.run(main())
