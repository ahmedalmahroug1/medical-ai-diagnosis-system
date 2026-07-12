"""
run_kb_rerank_interview_ablation.py
-----------------------------------
INTERVIEW-mode counterpart of run_kb_rerank_ablation.py. Instead of dumping all
symptoms (DIRECT), the full system actually INTERVIEWS an LLM patient simulator
(gpt-4o-mini answers the system's questions), then converges to the milestone —
the realistic deployment mode. We run it twice on the same 108 DDXPlus cases:

    OFF: kb_rerank disabled  -> kb_rerank_interview_off_results.jsonl
    ON : kb_rerank enabled   -> kb_rerank_interview_on_results.jsonl

then compare top-1 / top-5. This answers the open question the DIRECT ablation
cannot: does the KB re-ranking help once the interview's extraction bottleneck is
in play (where the KB's own symptom extraction is also starved)?

Resume-safe + multi-pass: a network-failed case is not persisted, so it retries on
the next pass; each launch skips done cases.

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python run_kb_rerank_interview_ablation.py
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path

import sys
sys.path.insert(0, ".")

from app.evaluation.benchmarks import load_ddxplus
from app.evaluation.compare import EvalConfig, _build_service
from app.evaluation.harness import EvaluationHarness
from app.evaluation.patient import llm_patient_factory
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from app.persistence.database import Database
from app.persistence.store import ConsultationStore

from run_topk_100 import _ranked_system, topk_hit, KS

MODEL = "gpt-4o-mini"
DDXPLUS_DIR = "ddxplus"
MAX_PASSES = 8

CONFIGS = [
    ("off", Path("kb_rerank_interview_off_results.jsonl"),
     EvalConfig(name="kb_rerank interview off", reasoning_model=MODEL, fast_model=MODEL,
                use_pubmed=False, use_kb_rerank=False)),
    ("on", Path("kb_rerank_interview_on_results.jsonl"),
     EvalConfig(name="kb_rerank interview on", reasoning_model=MODEL, fast_model=MODEL,
                use_pubmed=False, use_kb_rerank=True)),
]


def _load_done(out: Path) -> dict:
    done = {}
    if out.exists():
        for ln in out.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln); done[r["id"]] = r
    return done


async def _run_one(tag: str, out: Path, cfg: EvalConfig, vigs, patient_gw) -> None:
    for p in range(1, MAX_PASSES + 1):
        done = _load_done(out)
        todo = [v for v in vigs if v.id not in done]
        if not todo:
            break
        print(f"\n[{tag}] pass {p}/{MAX_PASSES}: {len(done)}/{len(vigs)} done, {len(todo)} remaining")
        got = 0
        for v in todo:
            db = Database(":memory:")
            await db.connect()
            try:
                service = _build_service(db, cfg)
                store = ConsultationStore(db)
                harness = EvaluationHarness(
                    service, store, responder_factory=llm_patient_factory(patient_gw))
                t0 = time.perf_counter()
                state = await service.start()
                sid = state.session.session_id
                await harness._apply_patient_context(sid, v)
                await harness._drive(sid, v, harness._responder_factory(v))
                lat = time.perf_counter() - t0
                final = await store.load(sid)
                working = final.visit.working_diagnosis if final else None
                candidates = _ranked_system(working)
                if not candidates:
                    # treat as a failed case -> retry next pass, do not persist
                    continue
                row = {"id": v.id, "expected": v.expected_condition,
                       "candidates": candidates[:10], "latency_s": round(lat, 1),
                       "converged": working is not None}
                with out.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                got += 1
                acc = v.acceptable
                mark = "OK" if topk_hit(candidates, v.expected_condition, acc, 1) else \
                       ("t5" if topk_hit(candidates, v.expected_condition, acc, 5) else "X")
                print(f"  [{tag}] {mark:3s} {v.expected_condition:28s} -> {candidates[0]}")
            except Exception as exc:  # noqa: BLE001 - retry on next pass
                print(f"  [{tag}] ERR {v.expected_condition}: {str(exc)[:80]}")
            finally:
                await db.close()
        print(f"  [{tag}] pass {p}: +{got}")
        if got == 0:
            print(f"  [{tag}] no progress (network?) — stopping early")
            break


def _score(out: Path):
    from app.evaluation.benchmarks import expected_and_acceptable
    from app.evaluation.metrics import condition_matches
    rows = _load_done(out)
    h = {k: 0 for k in KS}
    for r in rows.values():
        acc = expected_and_acceptable(r["expected"])[1]
        rk = next((i for i, c in enumerate(r["candidates"], 1)
                   if condition_matches(c, r["expected"], acc)), 0)
        for k in KS:
            if 0 < rk <= k:
                h[k] += 1
    return h, len(rows)


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")
    vigs = load_ddxplus(DDXPLUS_DIR, per_pathology=3, seed=0, non_emergent_only=True)
    patient_gw = make_gateway(models={ModelTier.FAST: MODEL, ModelTier.REASONING: MODEL})
    print(f"KB-rerank INTERVIEW ablation — {len(vigs)} cases x 2 modes, {MODEL}, interview + LLM patient")

    for tag, out, cfg in CONFIGS:
        await _run_one(tag, out, cfg, vigs, patient_gw)

    print("\n" + "=" * 60)
    for tag, out, _ in CONFIGS:
        h, n = _score(out)
        if n:
            print(f"INTERVIEW {tag.upper():3s} — {n}/{len(vigs)}: " +
                  "  ".join(f"top-{k}={h[k]*100//n}%" for k in KS))
    print("Compare with: this script re-run, or the analysis snippet.")


if __name__ == "__main__":
    asyncio.run(main())
