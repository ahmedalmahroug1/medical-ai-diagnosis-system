"""
run_llm_interview.py
--------------------
RAW-LLM interview baseline — NO system, NO milestone. A plain gpt-4o-mini plays the
DOCTOR: it interviews the LLM patient simulator (also gpt-4o-mini, answering from the
hidden DDXPlus case), one question at a time, then gives a ranked differential.

This is the missing baseline between:
  * Direct LLM (open-book)   — LLM gets ALL symptoms at once   -> 52% top-1
  * System INTERVIEW         — the full CDSS interviews        -> 32% top-1
  * THIS: LLM INTERVIEW      — the LLM itself interviews freely -> ?

It answers: is the system's interview machinery helping or hurting, versus just
letting the LLM ask its own questions? Same 108 DDXPlus cases, same scorer.

Resume-safe + multi-pass (a network-failed case is not persisted, so it retries).

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python run_llm_interview.py
"""
from __future__ import annotations

import asyncio
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, ".")

from app.evaluation.benchmarks import load_ddxplus, expected_and_acceptable
from app.evaluation.patient import LLMPatientSimulator
from app.llm.base import ModelTier
from app.llm.factory import make_gateway

from run_topk_100 import topk_hit, KS

MODEL = "gpt-4o-mini"
DDXPLUS_DIR = "ddxplus"
OUT = Path("llm_interview_results.jsonl")
MAX_QUESTIONS = 10
MAX_PASSES = 8

_DOCTOR_SYS = (
    "You are an expert physician conducting a focused diagnostic interview with a "
    "patient. Ask ONE clear question at a time, in plain language, to narrow the "
    "diagnosis — history, associated symptoms, timing, risk factors, medications. "
    "Do not explain yourself; reply with ONLY your next question. When you have "
    "enough information to commit to a differential (or after about 10 questions), "
    "reply with exactly the single word DIAGNOSE."
)

_DIAGNOSE_SYS = (
    "You are an expert physician. From the interview transcript, give your ranked "
    "differential diagnosis: the most likely conditions first, up to 10, as specific "
    "condition names (not categories like 'infection'). Return ONLY JSON: "
    '{"differential": ["...", "..."]}.'
)


def _load_done() -> dict:
    done = {}
    if OUT.exists():
        for ln in OUT.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln); done[r["id"]] = r
    return done


async def _interview_one(gw, v) -> list[str] | None:
    """Run the doctor↔patient interview, return the doctor's ranked differential."""
    patient = LLMPatientSimulator(gw, v, model=ModelTier.FAST)
    # Start the doctor COLD with a neutral opening (the DDXPlus chief_complaint field
    # leaks a Q&A pair, so we don't use it); the patient simulator reveals the real
    # complaint naturally once the doctor asks.
    transcript = "Patient: I haven't been feeling well and wanted to get checked.\n"
    try:
        for turn in range(MAX_QUESTIONS):
            q = (await gw.complete_text(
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
        data = await gw.complete_structured(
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
    vigs = load_ddxplus(DDXPLUS_DIR, per_pathology=3, seed=0, non_emergent_only=True)
    gw = make_gateway(models={ModelTier.FAST: MODEL, ModelTier.REASONING: MODEL})
    print(f"RAW-LLM INTERVIEW baseline — {len(vigs)} cases, {MODEL} doctor interviews {MODEL} patient")

    for p in range(1, MAX_PASSES + 1):
        done = _load_done()
        todo = [v for v in vigs if v.id not in done]
        if not todo:
            break
        print(f"\n--- pass {p}/{MAX_PASSES}: {len(done)}/{len(vigs)} done, {len(todo)} remaining ---")
        got = 0
        for v in todo:
            cands = await _interview_one(gw, v)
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

    # ── final score ──────────────────────────────────────────────────────────
    from app.evaluation.metrics import condition_matches
    done = _load_done()
    h = {k: 0 for k in KS}
    for r in done.values():
        acc = expected_and_acceptable(r["expected"])[1]
        rk = next((i for i, c in enumerate(r["candidates"], 1)
                   if condition_matches(c, r["expected"], acc)), 0)
        for k in KS:
            if 0 < rk <= k:
                h[k] += 1
    n = len(done)
    print("\n" + "=" * 56)
    tag = "COMPLETE" if n == len(vigs) else f"PARTIAL {n}/{len(vigs)}"
    print(f"RAW-LLM INTERVIEW — {tag}")
    if n:
        for k in KS:
            print(f"  top-{k:<3} {h[k]:>3}/{n}  ({h[k]*100//n}%)")
        print("  (compare: Direct-LLM open-book 52% · System-interview 32%)")


if __name__ == "__main__":
    asyncio.run(main())
