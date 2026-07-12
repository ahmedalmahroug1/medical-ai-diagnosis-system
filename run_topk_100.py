"""
run_topk_100.py
---------------
تقييم top-1/3/5/10 على 108 حالة (per_pathology=3, non_emergent, DDXPlus).
يشغّل:
  - Direct LLM:  gpt-4o-mini و gpt-4o (zero-shot JSON, سريع ~15 دقيقة)
  - Full System: gpt-4o-mini / no-RAG  (interview loop, ~2.5 ساعة)

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python run_topk_100.py
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, ".")
os.environ.setdefault("ENABLE_SAFETY_GUARD", "false")

from pydantic import BaseModel

from app.evaluation.benchmarks import load_ddxplus
from app.evaluation.compare import EvalConfig, _build_service
from app.evaluation.harness import EvaluationHarness
from app.evaluation.metrics import condition_matches
from app.evaluation.patient import llm_patient_factory
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from app.persistence.database import Database
from app.persistence.store import ConsultationStore

DDXPLUS_DIR  = os.environ.get("DDXPLUS_DIR", "ddxplus")
PATIENT_MODEL = "gpt-4o-mini"
KS = (1, 3, 5, 10)


# ── helpers ───────────────────────────────────────────────────────────────────

def sep(c="-", n=84): return c * n


def topk_hit(candidates: list[str], expected: str, acceptable: tuple[str,...], k: int) -> int:
    """Return 1-based rank if found in top-k, else 0."""
    for i, cand in enumerate(candidates[:k], 1):
        if condition_matches(cand, expected, acceptable):
            return i
    return 0


def hits_summary(rows: list[dict], total: int) -> str:
    parts = []
    for k in KS:
        h = sum(1 for r in rows if r.get(f"top{k}"))
        parts.append(f"top-{k}: {h}/{total} ({h*100//total}%)")
    return "   ".join(parts)


def _ranked_system(working) -> list[str]:
    """Build candidate list from WorkingDiagnosis: primary first, then differential."""
    if working is None:
        return []
    ranked: list[str] = []
    primary = (working.condition or "").strip()
    if primary:
        ranked.append(primary)
    for h in sorted(working.differential, key=lambda h: h.confidence, reverse=True):
        name = (h.condition or "").strip()
        if name and not any(condition_matches(name, e) for e in ranked):
            ranked.append(name)
    return ranked


# ── PART A: Direct LLM (zero-shot JSON) ───────────────────────────────────────

class DirectResponse(BaseModel):
    diagnosis: str = ""
    confidence: float = 0.5
    differential: list[str] = []
    reasoning: str = ""


DIRECT_SYS = "You are an experienced clinical diagnostician. Respond only with valid JSON."

DIRECT_USER = """\
Given the patient information below, provide your diagnostic assessment.

Patient JSON:
{patient_json}

Return JSON with this structure:
{{
  "diagnosis": "most likely condition (specific name)",
  "confidence": 0.0-1.0,
  "differential": [
    "2nd most likely",
    "3rd most likely",
    "4th most likely",
    "5th most likely",
    "6th most likely",
    "7th most likely",
    "8th most likely",
    "9th most likely",
    "10th most likely"
  ],
  "reasoning": "brief clinical reasoning"
}}

Important: list at least 9 differential diagnoses. Use specific medical condition names.
"""


async def run_direct_llm(vignettes: list, model_name: str, gw) -> dict:
    label = f"Direct LLM / {model_name}"
    out   = Path(f"topk100_direct_{model_name.replace('-','').replace('.','')}.jsonl")
    out.write_text("", encoding="utf-8")

    print(f"\n{sep('=')}\n{label}\n{sep('=')}")

    total = len(vignettes)
    rows  = []
    hits  = {k: 0 for k in KS}

    for i, v in enumerate(vignettes, 1):
        patient = {
            "chief_complaint": v.chief_complaint,
            "case_description": v.case_description or "",
        }
        if v.age:       patient["age"] = v.age
        if v.sex.value != "unknown": patient["sex"] = v.sex.value
        if v.chronic_conditions: patient["chronic_conditions"] = list(v.chronic_conditions)

        t0 = time.perf_counter()
        try:
            result = await gw.complete_typed(
                DirectResponse,
                system=DIRECT_SYS,
                user=DIRECT_USER.format(patient_json=json.dumps(patient, ensure_ascii=False, indent=2)),
                model=ModelTier.REASONING,
            )
            lat = time.perf_counter() - t0

            candidates = [result.diagnosis] + [d for d in result.differential if d and not condition_matches(d, result.diagnosis)]

            row = {"n": i, "id": v.id, "expected": v.expected_condition,
                   "candidates": candidates[:10], "latency_s": lat}
            for k in KS:
                rank = topk_hit(candidates, v.expected_condition, v.acceptable, k)
                row[f"top{k}"] = rank > 0
                if rank > 0: hits[k] += 1

            marker = "OK" if row["top1"] else ("t3" if row["top3"] else ("t5" if row["top5"] else ("t10" if row["top10"] else "X ")))
            print(f"[{i:03d}/{total}] {marker}  {v.expected_condition}")
            if not row["top1"]:
                print(f"         -> {candidates[0] if candidates else '?'}")

        except Exception as exc:
            lat = time.perf_counter() - t0
            print(f"[{i:03d}/{total}] ERR  {v.expected_condition}: {exc}")
            row = {"n": i, "id": v.id, "expected": v.expected_condition,
                   "error": str(exc), "latency_s": lat}
            for k in KS: row[f"top{k}"] = False

        rows.append(row)
        with out.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"\n{label}: {hits_summary(rows, total)}")
    return {"label": label, "total": total, "hits": hits, "rows": rows}


# ── PART B: Full System (interview loop) ──────────────────────────────────────

async def run_full_system(vignettes: list, cfg: EvalConfig, patient_gw) -> dict:
    label = f"Full System / {cfg.name}"
    out   = Path(f"topk100_system_{cfg.name.replace('/', '_').replace(' ', '').lower()}.jsonl")
    out.write_text("", encoding="utf-8")

    print(f"\n{sep('=')}\n{label}\n{sep('=')}")

    total = len(vignettes)
    rows  = []
    hits  = {k: 0 for k in KS}

    for i, v in enumerate(vignettes, 1):
        db = Database(":memory:")
        await db.connect()
        try:
            service = _build_service(db, cfg)
            store   = ConsultationStore(db)
            harness = EvaluationHarness(
                service, store, responder_factory=llm_patient_factory(patient_gw)
            )
            t0 = time.perf_counter()
            state = await service.start()
            sid   = state.session.session_id
            await harness._apply_patient_context(sid, v)
            await harness._drive(sid, v, harness._responder_factory(v))
            lat = time.perf_counter() - t0

            final   = await store.load(sid)
            working = final.visit.working_diagnosis if final else None
            candidates = _ranked_system(working)

            row = {"n": i, "id": v.id, "expected": v.expected_condition,
                   "candidates": candidates[:10], "latency_s": lat,
                   "converged": working is not None}
            for k in KS:
                rank = topk_hit(candidates, v.expected_condition, v.acceptable, k)
                row[f"top{k}"] = rank > 0
                if rank > 0: hits[k] += 1

            marker = "OK" if row["top1"] else ("t3" if row["top3"] else ("t5" if row["top5"] else ("t10" if row["top10"] else "X ")))
            so_far = f"t1={hits[1]}/{i} ({hits[1]*100//i}%)  t3={hits[3]}/{i} ({hits[3]*100//i}%)"
            print(f"[{i:03d}/{total}] {marker}  {v.expected_condition}  |  {so_far}")

        except Exception as exc:
            lat = time.perf_counter() - t0
            print(f"[{i:03d}/{total}] ERR  {v.expected_condition}: {exc}")
            row = {"n": i, "id": v.id, "expected": v.expected_condition,
                   "error": str(exc), "latency_s": lat}
            for k in KS: row[f"top{k}"] = False
        finally:
            await db.close()

        rows.append(row)
        with out.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"\n{label}: {hits_summary(rows, total)}")
    return {"label": label, "total": total, "hits": hits, "rows": rows}


# ── main ──────────────────────────────────────────────────────────────────────

async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")

    vignettes = load_ddxplus(DDXPLUS_DIR, per_pathology=3, seed=0, non_emergent_only=True)
    total = len(vignettes)
    print(f"Loaded {total} vignettes (per_pathology=3, non-emergent)")
    print(f"Started {datetime.now():%Y-%m-%d %H:%M:%S}\n")

    patient_gw = make_gateway(
        models={ModelTier.FAST: PATIENT_MODEL, ModelTier.REASONING: PATIENT_MODEL}
    )
    mini_gw = make_gateway(
        models={ModelTier.FAST: "gpt-4o-mini", ModelTier.REASONING: "gpt-4o-mini"}
    )
    gpt4o_gw = make_gateway(
        models={ModelTier.FAST: "gpt-4o", ModelTier.REASONING: "gpt-4o"}
    )

    all_results = []

    # ── A1: Direct LLM — gpt-4o-mini ─────────────────────────────────────────
    all_results.append(await run_direct_llm(vignettes, "gpt-4o-mini", mini_gw))

    # ── A2: Direct LLM — gpt-4o ──────────────────────────────────────────────
    all_results.append(await run_direct_llm(vignettes, "gpt-4o", gpt4o_gw))

    # ── B: Full System — gpt-4o-mini / no-RAG ────────────────────────────────
    cfg_norag = EvalConfig(
        name="gpt-4o-mini / no-RAG",
        reasoning_model="gpt-4o-mini",
        fast_model="gpt-4o-mini",
        use_pubmed=False,
    )
    all_results.append(await run_full_system(vignettes, cfg_norag, patient_gw))

    # ── Final table ───────────────────────────────────────────────────────────
    header = f"\n{sep('=')}\nFINAL TOP-K COMPARISON  ({total} cases, per_pathology=3, DDXPlus)\n{sep('=')}"
    col_hdr = f"{'Configuration':<35} {'top-1':>10} {'top-3':>10} {'top-5':>10} {'top-10':>10}"
    divider = sep("-", 79)

    lines = [header, col_hdr, divider]
    for r in all_results:
        n = r["total"]
        h = r["hits"]
        row = (f"{r['label']:<35} "
               f"{h[1]}/{n} ({h[1]*100//n}%):>10  "
               f"{h[3]}/{n} ({h[3]*100//n}%):>10  "
               f"{h[5]}/{n} ({h[5]*100//n}%):>10  "
               f"{h[10]}/{n} ({h[10]*100//n}%):>10")
        # simpler format
        cols = [f"{h[k]}/{n} ({h[k]*100//n}%)" for k in KS]
        lines.append(f"{r['label']:<35} {cols[0]:>12} {cols[1]:>12} {cols[2]:>12} {cols[3]:>12}")

    text = "\n".join(lines)
    print(text)
    Path("topk100_results.txt").write_text(text + "\n", encoding="utf-8")
    print(f"\nSaved to topk100_results.txt")


if __name__ == "__main__":
    asyncio.run(main())
