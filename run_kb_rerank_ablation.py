"""
run_kb_rerank_ablation.py
-------------------------
Ablation for the new `kb_rerank` milestone node: run the SAME 108 DDXPlus cases
through the full system in DIRECT (open-book, no-RAG) mode twice —

    OFF : Milestone(kb_rerank=None)        -> kb_rerank_off_results.jsonl
    ON  : Milestone(kb_rerank=KBReranker()) -> kb_rerank_on_results.jsonl

— then compare top-1 / top-5 on the same cases. DIRECT mode isolates the ranking
change from the interview/extraction bottleneck, so any delta is attributable to the
re-ranking layer alone.

Resume-safe and network-robust: a case is persisted only when the milestone produces
candidates; failed/empty runs are retried on the next pass (so a transient timeout is
never frozen as a wrong answer). Multiple passes per mode until done or no progress.

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python run_kb_rerank_ablation.py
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
from app.evaluation.metrics import condition_matches
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from app.orchestration.service import ConsultationService
from app.paths.diagnosis import DiagnosisPath, Milestone
from app.paths.diagnosis.kb_prior import KBReranker
from app.paths.treatment import TreatmentPath
from app.persistence.database import Database
from app.persistence.store import ConsultationStore
from app.routing import LLMClassifier, Router
from app.safety.guard import SafetyGuard

from run_topk_100 import _ranked_system, topk_hit, KS
from run_system_direct import _full_symptom_message

DDXPLUS_DIR = os.environ.get("DDXPLUS_DIR", "ddxplus")
MODEL = "gpt-4o-mini"
MAX_PASSES = 6


def _build_service(db, gateway, kb_rerank):
    store = ConsultationStore(db)
    guard = SafetyGuard(gateway)
    router = Router(LLMClassifier(gateway))
    milestone = Milestone(gateway, retrievers=(), kb_rerank=kb_rerank,
                          node_timeout_s=settings.MILESTONE_NODE_TIMEOUT_S)
    router.register(DiagnosisPath(gateway, milestone=milestone, max_interview_iterations=1))
    router.register(TreatmentPath(gateway))
    return ConsultationService(store=store, guard=guard, router=router)


def _load_done(out: Path) -> dict:
    done = {}
    if out.exists():
        for ln in out.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln); done[r["id"]] = r
    return done


async def _one_case(gateway, kb_rerank, v):
    db = Database(":memory:")
    await db.connect()
    try:
        service = _build_service(db, gateway, kb_rerank)
        store = ConsultationStore(db)
        state = await service.start()
        sid = state.session.session_id
        st = await store.load(sid)
        if st is not None:
            st.patient.age = v.age
            st.patient.sex = v.sex
            st.patient.chronic_conditions = list(v.chronic_conditions)
            await store.patients.save(st.patient)
        outcome = await service.send(session_id=sid, message=_full_symptom_message(v))
        guard_ct = 0
        while outcome.phase is not DiagnosticPhase.COMPLETE and not outcome.escalated and guard_ct < 3:
            outcome = await service.send(session_id=sid, message="That's all I can tell you.")
            guard_ct += 1
        final = await store.load(sid)
        working = final.visit.working_diagnosis if final else None
        return _ranked_system(working)
    finally:
        await db.close()


async def run_mode(mode: str, gateway, vigs) -> Path:
    out = Path(f"kb_rerank_{mode}_results.jsonl")
    kb_rerank = KBReranker() if mode == "on" else None
    for p in range(1, MAX_PASSES + 1):
        done = _load_done(out)
        todo = [v for v in vigs if v.id not in done]
        if not todo:
            break
        print(f"\n[{mode.upper()}] pass {p}/{MAX_PASSES}: {len(done)}/{len(vigs)} done, "
              f"{len(todo)} remaining")
        got = 0
        for v in todo:
            expected = v.expected_condition
            acc = expected_and_acceptable(expected)[1]
            try:
                candidates = await _one_case(gateway, kb_rerank, v)
            except Exception as e:  # noqa: BLE001 - transient (often network); retry next pass
                print(f"  ERR {expected[:28]}: {str(e)[:70]}")
                continue
            if not candidates:
                continue  # no working dx (often a timeout) -> retry next pass, don't persist
            row = {"id": v.id, "expected": expected, "candidates": candidates[:10]}
            with out.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            got += 1
            rank = next((j for j, c in enumerate(candidates, 1)
                         if condition_matches(c, expected, acc)), 0)
            mark = "OK" if rank == 1 else (f"t{rank}" if 0 < rank <= 10 else "X ")
            print(f"  [{mode}] {mark:4s} {expected:28s} -> {candidates[0]}")
        print(f"  [{mode}] pass {p}: +{got}")
        if got == 0:
            print(f"  [{mode}] no progress (network?) — stopping early")
            break
    return out


def _score(path: Path):
    rows = {json.loads(l)["id"]: json.loads(l)
            for l in path.read_text(encoding="utf-8").splitlines() if l.strip()} if path.exists() else {}
    return rows


def _compare(off: Path, on: Path):
    a, b = _score(off), _score(on)
    ids = [i for i in a if i in b]
    if not ids:
        print("\nno overlapping completed cases yet."); return
    hits = {"off": {k: 0 for k in KS}, "on": {k: 0 for k in KS}}
    for i in ids:
        for tag, store in (("off", a), ("on", b)):
            r = store[i]
            acc = expected_and_acceptable(r["expected"])[1]
            rk = next((j for j, c in enumerate(r["candidates"], 1)
                       if condition_matches(c, r["expected"], acc)), 0)
            for k in KS:
                if 0 < rk <= k:
                    hits[tag][k] += 1
    n = len(ids)
    print("\n" + "=" * 60)
    print(f"KB-RERANK ABLATION — same {n} cases, DIRECT open-book, {MODEL}")
    print("  k       OFF          ON           delta")
    for k in KS:
        o, w = hits["off"][k], hits["on"][k]
        print(f"  top-{k:<3}  {o:3d}/{n}({o*100//n:2d}%)  {w:3d}/{n}({w*100//n:2d}%)  "
              f"{(w-o)*100//n:+d} pp")
    print("  → keep kb_rerank only if top-1 / top-5 improve.")


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")
    vigs = load_ddxplus(DDXPLUS_DIR, per_pathology=3, seed=0, non_emergent_only=True)
    gateway = make_gateway(models={ModelTier.FAST: MODEL, ModelTier.REASONING: MODEL})
    print(f"KB-rerank ablation — {len(vigs)} cases × 2 modes, {MODEL}, DIRECT no-RAG")
    off = await run_mode("off", gateway, vigs)
    on = await run_mode("on", gateway, vigs)
    _compare(off, on)


if __name__ == "__main__":
    asyncio.run(main())
