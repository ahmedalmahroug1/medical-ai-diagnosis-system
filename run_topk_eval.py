"""
run_topk_eval.py
----------------
DDXPlus eval بمقياس top-k بدل top-1.

بدل أن نحكم على النظام بتشخيصه الأول فقط، نأخذ قائمة المرشّحين المرتّبة
(working diagnosis + الـ differential) وننظر هل المرض الصحيح ضمن أول 3 أم لا.
هذا هو المقياس الصحيح لمعيار تشخيص تفاضلي مثل DDXPlus.

الترتيب لكل حالة:
    rank[0] = التشخيص النهائي (working.condition)
    rank[1:] = باقي الـ differential حسب الثقة تنازلياً (بعد إزالة المكرّر)

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python run_topk_eval.py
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
from app.evaluation.metrics import condition_matches
from app.evaluation.patient import llm_patient_factory
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from app.persistence.database import Database
from app.persistence.store import ConsultationStore

DDXPLUS_DIR = os.environ.get("DDXPLUS_DIR", "ddxplus")
TOPK = 3
PATIENT_MODEL = "gpt-4o-mini"

CONFIGS: tuple[EvalConfig, ...] = (
    EvalConfig(name="gpt-4o-mini / no-RAG", reasoning_model="gpt-4o-mini",
               fast_model="gpt-4o-mini", use_pubmed=False),
    EvalConfig(name="gpt-4o-mini / PubMed-RAG", reasoning_model="gpt-4o-mini",
               fast_model="gpt-4o-mini", use_pubmed=True, pubmed_max_results=5),
)


def _sep(c="-", n=84):
    return c * n


def _ranked_candidates(working) -> list[str]:
    """Build the system's ranked candidate list: final dx first, then the rest
    of the differential by descending confidence, de-duplicated by matching."""
    if working is None:
        return []
    ranked: list[str] = []
    primary = (working.condition or "").strip()
    if primary:
        ranked.append(primary)
    hyps = sorted(working.differential, key=lambda h: h.confidence, reverse=True)
    for h in hyps:
        name = (h.condition or "").strip()
        if not name:
            continue
        # skip if it already matches something in the list (avoid dup of primary)
        if any(condition_matches(name, existing) for existing in ranked):
            continue
        ranked.append(name)
    return ranked


def _topk_hit(candidates: list[str], expected: str, acceptable: tuple[str, ...], k: int) -> int:
    """Return the 1-based rank at which expected first matches, or 0 if not in top-k."""
    for idx, cand in enumerate(candidates[:k], start=1):
        if condition_matches(cand, expected, acceptable):
            return idx
    return 0


async def run_config(cfg: EvalConfig, vignettes, patient_gw) -> dict:
    print(f"\n{_sep('=')}")
    print(f"CONFIG: {cfg.name}")
    print(_sep("="))

    total = len(vignettes)
    top1 = top3 = 0
    rows = []
    jsonl = Path(f"topk_{cfg.name.replace('/', '_').replace(' ', '')}.jsonl")
    jsonl.write_text("", encoding="utf-8")

    for i, v in enumerate(vignettes, 1):
        db = Database(":memory:")
        await db.connect()
        try:
            service = _build_service(db, cfg)
            store = ConsultationStore(db)
            harness = EvaluationHarness(
                service, store, responder_factory=llm_patient_factory(patient_gw)
            )
            t0 = datetime.now()
            # drive the consultation (run_one drives + scores top-1 for us)
            state = await service.start()
            sid = state.session.session_id
            await harness._apply_patient_context(sid, v)
            await harness._drive(sid, v, harness._responder_factory(v))
            lat = (datetime.now() - t0).total_seconds()

            final = await store.load(sid)
            working = final.visit.working_diagnosis if final else None
            candidates = _ranked_candidates(working)
            acceptable = v.acceptable

            rank = _topk_hit(candidates, v.expected_condition, acceptable, TOPK)
            hit1 = rank == 1
            hit3 = rank in (1, 2, 3)
            if hit1:
                top1 += 1
            if hit3:
                top3 += 1

            m1 = "1" if hit1 else "."
            m3 = "3" if hit3 else "."
            print(f"\n[{i:02d}/{total}] top1={m1} top3={m3}  {v.expected_condition}")
            for j, c in enumerate(candidates[:TOPK], 1):
                marker = "<<" if (rank == j) else "  "
                print(f"        {j}. {c} {marker}")
            print(f"        running: top1 {top1}/{i} = {top1/i:.0%}   "
                  f"top3 {top3}/{i} = {top3/i:.0%}   lat {lat:.0f}s")

            row = {
                "n": i, "id": v.id, "expected": v.expected_condition,
                "candidates": candidates[:TOPK], "rank": rank,
                "top1": hit1, "top3": hit3, "latency_s": lat,
            }
            rows.append(row)
            with jsonl.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        except Exception as exc:
            print(f"\n[{i:02d}/{total}] ERROR — {v.expected_condition}: {exc}")
            rows.append({"n": i, "expected": v.expected_condition, "error": str(exc),
                         "top1": False, "top3": False})
        finally:
            await db.close()

    print(f"\n{cfg.name}:  top-1 = {top1}/{total} = {top1/total:.1%}   "
          f"top-3 = {top3}/{total} = {top3/total:.1%}")
    return {"name": cfg.name, "total": total, "top1": top1, "top3": top3, "rows": rows}


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")
    vignettes = load_ddxplus(DDXPLUS_DIR, per_pathology=1, seed=0, non_emergent_only=True)
    print(f"Loaded {len(vignettes)} vignettes — top-{TOPK} eval")
    print(f"Temp={os.environ.get('LLM_TEMPERATURE','?')}  Started {datetime.now():%H:%M:%S}")

    patient_gw = make_gateway(
        models={ModelTier.FAST: PATIENT_MODEL, ModelTier.REASONING: PATIENT_MODEL}
    )

    summaries = []
    for cfg in CONFIGS:
        summaries.append(await run_config(cfg, vignettes, patient_gw))

    # Final comparison table
    lines = [
        "", _sep("="),
        f"TOP-{TOPK} COMPARISON  (DDXPlus, {len(vignettes)} cases, per_pathology=1, seed=0)",
        _sep("="),
        f"{'configuration':<28} {'top-1':>10} {'top-3':>10}",
        _sep("-"),
    ]
    for s in summaries:
        t1 = f"{s['top1']}/{s['total']} ({s['top1']/s['total']:.0%})"
        t3 = f"{s['top3']}/{s['total']} ({s['top3']/s['total']:.0%})"
        lines.append(f"{s['name']:<28} {t1:>10} {t3:>10}")
    text = "\n".join(lines)
    print(text)
    Path("topk_results.txt").write_text(text + "\n", encoding="utf-8")
    print("\nSaved to topk_results.txt")


if __name__ == "__main__":
    asyncio.run(main())
