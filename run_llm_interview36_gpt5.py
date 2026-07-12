"""
run_llm_interview36_gpt5.py
---------------------------
RAW-LLM interview baseline, DOCTOR = gpt-5.4 (no system, no milestone), on the 36-case
DDXPlus subset (per_pathology=1). A plain gpt-5.4 plays the doctor: it interviews the
LLM patient simulator one question at a time, then gives a ranked differential.

The PATIENT is held FIXED at gpt-4o-mini (the same oracle the earlier baselines used)
so any difference is attributable to the DOCTOR model under test, not the patient.

Reference points (108-case set, doctor = gpt-4o-mini): raw LLM-interview = 39% top-1.
This run is the 36-case subset with a gpt-5.4 doctor — compare to a matched 36-case
gpt-4o-mini run for a clean head-to-head.

The OpenAI gateway passes only model/messages/temperature/response_format (no max_tokens),
all of which gpt-5.4 supports, so no gateway change is needed.

Resume-safe + multi-pass (a network-failed case is not persisted, so it retries).

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python run_llm_interview36_gpt5.py
"""
from __future__ import annotations

import asyncio
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, ".")

from app.evaluation.benchmarks import load_ddxplus, expected_and_acceptable
from app.evaluation.metrics import condition_matches
from app.evaluation.patient import LLMPatientSimulator
from app.llm.base import ModelTier
from app.llm.factory import make_gateway

from run_topk_100 import topk_hit, KS
from run_llm_interview import _DOCTOR_SYS, _DIAGNOSE_SYS, MAX_QUESTIONS

DOCTOR_MODEL = "gpt-5.4"
PATIENT_MODEL = "gpt-4o-mini"      # fixed oracle, for a fair doctor-model comparison
DDXPLUS_DIR = "ddxplus"
OUT = Path("llm_interview_gpt5_results.jsonl")
MAX_PASSES = 8


def _load_done() -> dict:
    done = {}
    if OUT.exists():
        for ln in OUT.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln); done[r["id"]] = r
    return done


async def _interview_one(doctor_gw, patient_gw, v) -> list[str] | None:
    """Doctor (gpt-5.4) interviews the fixed patient; return the ranked differential."""
    patient = LLMPatientSimulator(patient_gw, v, model=ModelTier.FAST)
    transcript = "Patient: I haven't been feeling well and wanted to get checked.\n"
    try:
        for turn in range(MAX_QUESTIONS):
            q = (await doctor_gw.complete_text(
                system=_DOCTOR_SYS,
                user=transcript + "\nDoctor (your next question, or DIAGNOSE if ready):",
                model=ModelTier.FAST,
            )).strip()
            if q.upper().startswith("DIAGNOSE"):
                break
            transcript += f"Doctor: {q}\n"
            ans = await patient.respond(question=q, turn_index=turn)
            if not ans:
                break
            transcript += f"Patient: {ans}\n"
        data = await doctor_gw.complete_structured(
            system=_DIAGNOSE_SYS,
            user=transcript + "\nGive your ranked differential as JSON.",
            model=ModelTier.FAST,
        )
    except Exception:  # noqa: BLE001 - network/parse failure -> retry next pass
        return None
    diff = data.get("differential") or data.get("diagnoses") or []
    return [str(d) for d in diff if str(d).strip()][:10]


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")
    vigs = load_ddxplus(DDXPLUS_DIR, per_pathology=1, seed=0, non_emergent_only=True)
    doctor_gw = make_gateway(models={ModelTier.FAST: DOCTOR_MODEL, ModelTier.REASONING: DOCTOR_MODEL})
    patient_gw = make_gateway(models={ModelTier.FAST: PATIENT_MODEL, ModelTier.REASONING: PATIENT_MODEL})
    print(f"RAW-LLM INTERVIEW — doctor={DOCTOR_MODEL}, patient={PATIENT_MODEL}, {len(vigs)} cases")

    for p in range(1, MAX_PASSES + 1):
        done = _load_done()
        todo = [v for v in vigs if v.id not in done]
        if not todo:
            break
        print(f"\n--- pass {p}/{MAX_PASSES}: {len(done)}/{len(vigs)} done, {len(todo)} remaining ---")
        got = 0
        for v in todo:
            cands = await _interview_one(doctor_gw, patient_gw, v)
            if not cands:
                continue
            row = {"id": v.id, "expected": v.expected_condition, "candidates": cands}
            with OUT.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            got += 1
            acc = expected_and_acceptable(v.expected_condition)[1]
            mark = "OK" if topk_hit(cands, v.expected_condition, acc, 1) else \
                   ("t5" if topk_hit(cands, v.expected_condition, acc, 5) else "X")
            print(f"  {mark:3s} {v.expected_condition:28s} -> {cands[0] if cands else '?'}")
        print(f"  pass {p}: +{got}")
        if got == 0:
            print("  no progress (network?) — stopping early")
            break

    rows = list(_load_done().values())
    n = len(rows)
    print("\n" + "=" * 56)
    tag = "COMPLETE" if n == len(vigs) else f"PARTIAL {n}/{len(vigs)}"
    print(f"RAW-LLM INTERVIEW (doctor={DOCTOR_MODEL}) — {tag}")
    if n:
        h = {k: 0 for k in KS}
        for r in rows:
            acc = expected_and_acceptable(r["expected"])[1]
            rk = next((i for i, c in enumerate(r["candidates"], 1)
                       if condition_matches(c, r["expected"], acc)), 0)
            for k in KS:
                if 0 < rk <= k:
                    h[k] += 1
        for k in KS:
            print(f"  top-{k:<3} {h[k]:>3}/{n}  ({h[k]*100//n}%)")


if __name__ == "__main__":
    asyncio.run(main())
