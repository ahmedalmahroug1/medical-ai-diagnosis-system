"""
run_ollama_direct.py
--------------------
نفس اختبار Direct LLM لكن مع نماذج Ollama المحلية.
يختبر qwen3:14b (الأفضل المتاح) على 108 حالة DDXPlus.

    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python run_ollama_direct.py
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
from app.evaluation.metrics import condition_matches
from app.llm.base import ModelTier
from app.llm.ollama_gateway import OllamaGateway

DDXPLUS_DIR = os.environ.get("DDXPLUS_DIR", "ddxplus")
KS = (1, 3, 5, 10)

# النموذج المختار: deepseek-r1:7b (نموذج استدلال، أصغر وأسرع)
OLLAMA_MODEL = "deepseek-r1:7b"


class DirectResponse(BaseModel):
    diagnosis: str = ""
    confidence: float = 0.5
    differential: list[str] = []
    reasoning: str = ""


DIRECT_SYS = (
    "You are an experienced clinical diagnostician. "
    "Respond ONLY with valid JSON. No explanation outside JSON."
)

DIRECT_USER = """\
Given the patient information below, provide your diagnostic assessment.

Patient:
{patient_json}

Return JSON with this exact structure:
{{
  "diagnosis": "most likely condition name",
  "confidence": 0.75,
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

List at least 9 differential diagnoses. Use specific medical condition names.
"""


def topk_hit(candidates: list[str], expected: str, acceptable: tuple, k: int) -> int:
    for i, cand in enumerate(candidates[:k], 1):
        if condition_matches(cand, expected, acceptable):
            return i
    return 0


def hits_str(rows: list[dict], total: int) -> str:
    return "   ".join(
        f"top-{k}: {sum(1 for r in rows if r.get(f'top{k}'))}/{total} "
        f"({sum(1 for r in rows if r.get(f'top{k}'))*100//total}%)"
        for k in KS
    )


async def run_ollama_direct(vignettes: list, model_name: str) -> dict:
    label = f"Ollama Direct / {model_name}"
    out = Path(f"topk100_ollama_{model_name.replace(':','_').replace('.','')}.jsonl")
    out.write_text("", encoding="utf-8")

    # Gateway with generous timeout (local models are slow)
    gw = OllamaGateway(
        models={ModelTier.FAST: model_name, ModelTier.REASONING: model_name},
        timeout=300.0,     # 5 min per call
        max_retries=2,
        temperature=0.0,
        auto_detect=False,
    )

    total = len(vignettes)
    rows = []
    hits = {k: 0 for k in KS}

    print(f"\n{'='*80}")
    print(f"Ollama Direct: {model_name}  ({total} cases)")
    print(f"Started: {datetime.now():%H:%M:%S}")
    print("="*80)

    for i, v in enumerate(vignettes, 1):
        patient = {"chief_complaint": v.chief_complaint}
        if v.case_description:
            patient["case_description"] = v.case_description
        if v.age is not None:
            patient["age"] = v.age
        if v.sex.value != "unknown":
            patient["sex"] = v.sex.value
        if v.chronic_conditions:
            patient["chronic_conditions"] = list(v.chronic_conditions)

        t0 = time.perf_counter()
        try:
            result = await gw.complete_typed(
                DirectResponse,
                system=DIRECT_SYS,
                user=DIRECT_USER.format(
                    patient_json=json.dumps(patient, ensure_ascii=False, indent=2)
                ),
                model=ModelTier.REASONING,
            )
            lat = time.perf_counter() - t0

            candidates = [result.diagnosis] + [
                d for d in result.differential
                if d and not condition_matches(d, result.diagnosis)
            ]

            row = {
                "n": i, "id": v.id, "expected": v.expected_condition,
                "candidates": candidates[:10], "latency_s": round(lat, 2),
            }
            for k in KS:
                rank = topk_hit(candidates, v.expected_condition, v.acceptable, k)
                row[f"top{k}"] = rank > 0
                if rank > 0:
                    hits[k] += 1

            marker = "OK" if row["top1"] else ("t3" if row["top3"] else ("t5" if row["top5"] else ("t10" if row["top10"] else "X ")))
            print(f"[{i:03d}/{total}] {marker}  {v.expected_condition:35s}  lat={lat:.0f}s")
            if not row["top1"]:
                print(f"         -> {candidates[0] if candidates else '?'}")
            print(f"         running: {hits_str(rows + [row], i)}")

        except Exception as exc:
            lat = time.perf_counter() - t0
            print(f"[{i:03d}/{total}] ERR  {v.expected_condition}: {exc}")
            row = {
                "n": i, "id": v.id, "expected": v.expected_condition,
                "error": str(exc)[:120], "latency_s": round(lat, 2),
            }
            for k in KS:
                row[f"top{k}"] = False

        rows.append(row)
        with out.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    await gw.aclose()

    print(f"\nFINAL — {label}")
    print(hits_str(rows, total))
    return {"label": label, "model": model_name, "total": total, "hits": hits, "rows": rows}


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")

    vignettes = load_ddxplus(DDXPLUS_DIR, per_pathology=3, seed=0, non_emergent_only=True)
    print(f"Loaded {len(vignettes)} vignettes")
    print(f"Model: {OLLAMA_MODEL}")

    result = await run_ollama_direct(vignettes, OLLAMA_MODEL)

    # Save summary
    n = result["total"]
    h = result["hits"]
    lines = [
        "",
        "="*80,
        f"OLLAMA DIRECT LLM TEST ({n} cases, per_pathology=3, DDXPlus)",
        f"Model: {OLLAMA_MODEL}",
        "="*80,
        f"{'Metric':<10} {'Hits':>8} {'Accuracy':>10}",
        "-"*40,
    ]
    for k in KS:
        lines.append(f"top-{k:<6} {h[k]:>4}/{n}   {h[k]*100//n:>6}%")

    # Compare with OpenAI results if available
    for fname, label in [
        ("topk100_direct_gpt4o.jsonl", "gpt-4o"),
        ("topk100_direct_gpt4omini.jsonl", "gpt-4o-mini"),
    ]:
        p = Path(fname)
        if p.exists():
            oai_rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
            if oai_rows:
                lines.append(f"\n{label} comparison:")
                for k in KS:
                    oh = sum(1 for r in oai_rows if r.get(f"top{k}"))
                    diff = h[k] - oh
                    sign = "+" if diff >= 0 else ""
                    lines.append(f"  top-{k}: {h[k]}/{n} ({h[k]*100//n}%)  vs  "
                                 f"{oh}/{len(oai_rows)} ({oh*100//len(oai_rows)}%)  "
                                 f"[{sign}{diff}]")

    text = "\n".join(lines)
    print(text)
    Path("ollama_direct_results.txt").write_text(text, encoding="utf-8")
    print(f"\nSaved to ollama_direct_results.txt")


if __name__ == "__main__":
    asyncio.run(main())
