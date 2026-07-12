"""
run_llm_direct.py
-----------------
اختبار مستقل: إرسال JSON كامل للـ LLM مباشرة دون البنية.

بدل تشغيل المريض الآدمي المحاكى والـ interview loop، نعطي الـ LLM:
  {
    "chief_complaint": "...",
    "demographics": {...},
    "symptoms": [...],
    "findings": {...}
  }

ونطلب:
  {
    "diagnosis": "condition name",
    "confidence": 0.0-1.0,
    "differential": [...]
  }

النتيجة: accuracy الـ LLM على نفس الحالات مقابل النظام الكامل.
هذا يظهر:
  - مساهمة الـ LLM وحده
  - مساهمة البنية (interview, multiple turns, discriminating questions)

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    python run_llm_direct.py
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

from app.evaluation.benchmarks import load_ddxplus
from app.evaluation.metrics import condition_matches
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class DirectDiagnosisRequest(BaseModel):
    """JSON request sent to LLM."""
    chief_complaint: str
    age: int | None = None
    sex: str | None = None
    chronic_conditions: list[str] = []
    symptoms: list[str] = []  # تحويل structured_symptoms إلى قائمة نصية


class DirectDiagnosisResponse(BaseModel):
    """JSON response from LLM."""
    diagnosis: str
    confidence: float = 0.5
    differential: list[str] = []
    reasoning: str = ""


PROMPT_TEMPLATE = """\
أنت طبيب ماهر. تم تقديم معلومات المريض كـ JSON.

المعلومات:
{patient_json}

بناءً على هذه المعلومات فقط (بدون أي أسئلة إضافية)، قدّم:
1. التشخيص الأرجح (condition name)
2. ثقتك فيه (0.0-1.0)
3. قائمة 3 تشخيصات بديلة محتملة

أرجع JSON:
{{
  "diagnosis": "الاسم الأساسي للمرض",
  "confidence": 0.7,
  "differential": ["alternative 1", "alternative 2", "alternative 3"],
  "reasoning": "سبب اختيارك"
}}
"""


async def test_direct_llm(vignettes: list, configs: dict) -> dict:
    """Test LLM directly on all vignettes. configs = {name: (reasoning_model, fast_model)}."""
    results = {}

    for cfg_name, (reasoning_model, fast_model) in configs.items():
        print(f"\n{'='*80}")
        print(f"CONFIG: {cfg_name}")
        print('='*80)

        gw = make_gateway(
            models={
                ModelTier.FAST: fast_model,
                ModelTier.REASONING: reasoning_model,
            }
        )

        correct_top1 = 0
        correct_top3 = 0
        rows = []
        jsonl = Path(f"direct_llm_{cfg_name.replace('/', '_').replace(' ', '')}.jsonl")
        jsonl.write_text("", encoding="utf-8")

        for i, v in enumerate(vignettes, 1):
            # بناء JSON للمريض
            symptoms = []
            if v.case_description:
                symptoms.append(v.case_description)

            req = DirectDiagnosisRequest(
                chief_complaint=v.chief_complaint,
                age=v.age,
                sex=v.sex.value if v.sex else None,
                chronic_conditions=list(v.chronic_conditions),
                symptoms=symptoms,
            )
            patient_json = json.dumps(req.model_dump(exclude_none=True), ensure_ascii=False, indent=2)

            prompt = PROMPT_TEMPLATE.format(patient_json=patient_json)

            # استدعاء الـ LLM
            try:
                result = await gw.complete_typed(
                    DirectDiagnosisResponse,
                    system="You are a clinical diagnostician.",
                    user=prompt,
                    model=ModelTier.REASONING,
                )

                diagnosis = result.diagnosis.strip() if result.diagnosis else ""
                confidence = result.confidence
                differential = result.differential or []

                # scoring
                hit_top1 = condition_matches(diagnosis, v.expected_condition, v.acceptable)
                hit_top3 = hit_top1 or any(
                    condition_matches(d, v.expected_condition, v.acceptable)
                    for d in differential[:3]
                )
                if hit_top1:
                    correct_top1 += 1
                if hit_top3:
                    correct_top3 += 1

                m1 = "1" if hit_top1 else "."
                m3 = "3" if hit_top3 else "."
                print(f"\n[{i:02d}/{len(vignettes)}] t1={m1} t3={m3}  {v.expected_condition}")
                print(f"  → {diagnosis} ({confidence:.0%})")
                if not hit_top1:
                    for j, d in enumerate(differential[:2], 1):
                        print(f"     alt{j}: {d}")

                row = {
                    "n": i,
                    "id": v.id,
                    "expected": v.expected_condition,
                    "diagnosis": diagnosis,
                    "confidence": confidence,
                    "differential": differential[:3],
                    "top1": hit_top1,
                    "top3": hit_top3,
                }
                rows.append(row)

                with jsonl.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")

            except Exception as exc:
                print(f"\n[{i:02d}/{len(vignettes)}] ERROR — {v.expected_condition}: {exc}")
                rows.append({"n": i, "expected": v.expected_condition, "error": str(exc)})

        acc1 = correct_top1 / len(vignettes) if vignettes else 0
        acc3 = correct_top3 / len(vignettes) if vignettes else 0
        print(f"\n{cfg_name}:  top-1 = {correct_top1}/{len(vignettes)} = {acc1:.1%}   "
              f"top-3 = {correct_top3}/{len(vignettes)} = {acc3:.1%}")

        results[cfg_name] = {
            "total": len(vignettes),
            "top1": correct_top1,
            "top3": correct_top3,
            "rows": rows,
        }

    return results


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")

    vignettes = load_ddxplus("ddxplus", per_pathology=1, seed=0, non_emergent_only=True)
    print(f"Loaded {len(vignettes)} vignettes — Direct LLM test (zero-shot JSON)")
    print(f"Temp={os.environ.get('LLM_TEMPERATURE','?')}  Started {datetime.now():%H:%M:%S}\n")

    # Test two configs: mini and 4o
    configs = {
        "gpt-4o-mini": ("gpt-4o-mini", "gpt-4o-mini"),
        "gpt-4o": ("gpt-4o", "gpt-4o"),
    }

    results = await test_direct_llm(vignettes, configs)

    # Summary table
    lines = [
        "",
        "="*80,
        f"DIRECT LLM TEST (zero-shot JSON, {len(vignettes)} cases)",
        "="*80,
        f"{'Model':<20} {'top-1':>15} {'top-3':>15}",
        "-"*80,
    ]
    for cfg_name in sorted(results.keys()):
        r = results[cfg_name]
        t1 = f"{r['top1']}/{r['total']} ({r['top1']/r['total']:.0%})"
        t3 = f"{r['top3']}/{r['total']} ({r['top3']/r['total']:.0%})"
        lines.append(f"{cfg_name:<20} {t1:>15} {t3:>15}")

    text = "\n".join(lines)
    print(text)
    Path("direct_llm_results.txt").write_text(text + "\n", encoding="utf-8")
    print("\nSaved to direct_llm_results.txt")


if __name__ == "__main__":
    asyncio.run(main())
