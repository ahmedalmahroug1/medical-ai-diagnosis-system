"""
run_system_direct.py
---------------------
Test the Full System in "open-book" mode: instead of the LLM interview, hand it ALL
the symptoms up front (the same content the Direct-LLM test received), force immediate
convergence (max_interview_iterations=1), and run the real milestone pipeline
(differential -> evidence -> working diagnosis). This isolates the system's
reasoning/ranking quality from its interview/extraction quality.

Comparison it enables (same 108 cases, gpt-4o-mini, no-RAG):
    Direct LLM            -> open-book, no system pipeline
    Full System DIRECT    -> open-book, WITH the milestone pipeline   (this script)
    Full System interview -> the normal interview loop (v2)

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python run_system_direct.py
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
from app.paths.treatment import TreatmentPath
from app.persistence.database import Database
from app.persistence.store import ConsultationStore
from app.routing import LLMClassifier, Router
from app.safety.guard import SafetyGuard

from run_topk_100 import _ranked_system, topk_hit, KS

DDXPLUS_DIR = os.environ.get("DDXPLUS_DIR", "ddxplus")
MODEL = "gpt-4o-mini"


def _build_service(db, gateway):
    """Service whose interview converges after ONE message (cap=1) so the full
    symptom dump goes straight to the milestone — no interview."""
    store = ConsultationStore(db)
    guard = SafetyGuard(gateway)
    router = Router(LLMClassifier(gateway))
    milestone = Milestone(gateway, retrievers=(), node_timeout_s=settings.MILESTONE_NODE_TIMEOUT_S)
    router.register(DiagnosisPath(gateway, milestone=milestone, max_interview_iterations=1))
    router.register(TreatmentPath(gateway))
    return ConsultationService(store=store, guard=guard, router=router)


def _full_symptom_message(v) -> str:
    """All the symptom material at once — the same content the Direct-LLM test got."""
    desc = (v.case_description or "").strip()
    for prefix in ("You are describing your situation to a doctor. Here is what is true about you:",
                   "Here is what is true about you:"):
        if prefix in desc:
            desc = desc[desc.index(prefix) + len(prefix):].strip()
    demo = []
    if v.age is not None:
        demo.append(f"{v.age} years old")
    if v.sex.value != "unknown":
        demo.append(v.sex.value)
    if v.chronic_conditions:
        demo.append("ongoing conditions: " + ", ".join(v.chronic_conditions))
    head = ("Here is everything about my situation. " + ("I am " + ", ".join(demo) + ". " if demo else ""))
    return f"{head}\n\nChief complaint: {v.chief_complaint}\n\nFull details: {desc}".strip()


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")

    vigs = load_ddxplus(DDXPLUS_DIR, per_pathology=3, seed=0, non_emergent_only=True)
    total = len(vigs)
    out = Path("topk100_system_direct.jsonl")
    # Resume: skip cases already written (the network stalls, so don't redo work).
    done_ids = set()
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

    print(f"Full System DIRECT (open-book, no interview) — {total} cases, {MODEL}, no-RAG")
    print("=" * 78)

    rows = []
    hits = {k: 0 for k in KS}
    for i, v in enumerate(vigs, 1):
        expected = v.expected_condition
        acc = expected_and_acceptable(expected)[1]
        if v.id in done_ids:
            continue
        db = Database(":memory:")
        await db.connect()
        try:
            service = _build_service(db, gateway)
            store = ConsultationStore(db)
            state = await service.start()
            sid = state.session.session_id
            # apply permanent patient tier
            st = await store.load(sid)
            if st is not None:
                st.patient.age = v.age
                st.patient.sex = v.sex
                st.patient.chronic_conditions = list(v.chronic_conditions)
                await store.patients.save(st.patient)

            t0 = time.perf_counter()
            outcome = await service.send(session_id=sid, message=_full_symptom_message(v))
            # cap=1 forces convergence; one more send if somehow still interviewing
            guard = 0
            while outcome.phase is not DiagnosticPhase.COMPLETE and not outcome.escalated and guard < 3:
                outcome = await service.send(session_id=sid, message="That's all I can tell you.")
                guard += 1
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
            mark = "OK" if row["top1"] else ("t3" if row["top3"] else
                   ("t5" if row["top5"] else ("t10" if row["top10"] else "X ")))
            sofar = f"t1={hits[1]}/{i} ({hits[1]*100//i}%) t5={hits[5]}/{i} ({hits[5]*100//i}%)"
            print(f"[{i:03d}/{total}] {mark} {expected:30s} -> "
                  f"{candidates[0] if candidates else '?'}  | {sofar}")
        except Exception as e:  # noqa: BLE001
            print(f"[{i:03d}/{total}] ERR {expected}: {e}")
            row = {"n": i, "id": v.id, "expected": expected, "error": str(e)[:160]}
            for k in KS:
                row[f"top{k}"] = False
        finally:
            await db.close()

        rows.append(row)
        with out.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    print("\n" + "=" * 78)
    print(f"FULL SYSTEM DIRECT — {total} cases")
    for k in KS:
        print(f"  top-{k:<3} {hits[k]:>3}/{total}  ({hits[k]*100//total}%)")
    print("\nSaved topk100_system_direct.jsonl (re-score with rescore_topk.py for honest top-k).")


if __name__ == "__main__":
    asyncio.run(main())
