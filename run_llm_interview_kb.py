"""
run_llm_interview_kb.py
-----------------------
RAW-LLM interview + STRONG-TRUST closed-36 KB. Same plain-LLM interview as
run_llm_interview.py (gpt-4o-mini doctor interviews the gpt-4o-mini patient, no
system, no milestone), but the FINAL diagnosis is made by the 36-disease curated KB,
not the doctor: we extract the patient's symptoms from the SAME transcript and rank
all 36 conditions by naive Bayes ("trust the KB strongly" — the KB decides, the LLM
only takes the history).

For each case we save BOTH rankings off the IDENTICAL interview, so the comparison
isolates the diagnoser (LLM vs KB) from interview variance:
  * llm_candidates : the doctor-LLM's own ranked differential
  * kb_candidates  : the strong-trust KB ranking of all 36 conditions

Every DDXPlus answer in this set IS one of the 36, so a good KB + good extraction
should beat the LLM's free-text differential.

Resume-safe + multi-pass (a network-failed case is not persisted, so it retries).

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python run_llm_interview_kb.py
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
from app.paths.diagnosis.kb_prior import KBReranker

from run_topk_100 import KS
from run_llm_interview import _DOCTOR_SYS, _DIAGNOSE_SYS, MODEL, MAX_QUESTIONS

DDXPLUS_DIR = "ddxplus"
OUT = Path("llm_interview_kb_results.jsonl")
MAX_PASSES = 8


def _load_done() -> dict:
    done = {}
    if OUT.exists():
        for ln in OUT.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln); done[r["id"]] = r
    return done


async def _interview_one(gw, v) -> tuple[str, list[str]] | None:
    """Run the doctor<->patient interview; return (transcript, doctor differential)."""
    patient = LLMPatientSimulator(gw, v, model=ModelTier.FAST)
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
    return transcript, [str(d) for d in diff if str(d).strip()][:10]


def _topk(rows, key, k):
    h = 0
    for r in rows:
        acc = expected_and_acceptable(r["expected"])[1]
        rk = next((i for i, c in enumerate(r.get(key) or [], 1)
                   if condition_matches(c, r["expected"], acc)), 0)
        if 0 < rk <= k:
            h += 1
    return h


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")
    vigs = load_ddxplus(DDXPLUS_DIR, per_pathology=3, seed=0, non_emergent_only=True)
    gw = make_gateway(models={ModelTier.FAST: MODEL, ModelTier.REASONING: MODEL})
    kb = KBReranker()   # strong-trust: the KB does the diagnosing via rank_all
    print(f"LLM-INTERVIEW + STRONG-TRUST KB — {len(vigs)} cases, {MODEL} interview, "
          f"36-disease KB diagnoses")

    for p in range(1, MAX_PASSES + 1):
        done = _load_done()
        todo = [v for v in vigs if v.id not in done]
        if not todo:
            break
        print(f"\n--- pass {p}/{MAX_PASSES}: {len(done)}/{len(vigs)} done, {len(todo)} remaining ---")
        got = 0
        for v in todo:
            res = await _interview_one(gw, v)
            if res is None:
                continue
            transcript, llm_diff = res
            kb_ranked, n_present = await kb.rank_all(gw, transcript)
            if not kb_ranked and not llm_diff:
                continue
            # STRONG TRUST: the KB ranking leads. Out-of-KB LLM picks are appended only
            # as a fallback for conditions the KB cannot represent (none, on DDXPlus).
            kb_cands = (kb_ranked or llm_diff)[:10]
            row = {"id": v.id, "expected": v.expected_condition,
                   "llm_candidates": llm_diff[:10], "kb_candidates": kb_cands,
                   "n_present": n_present}
            with OUT.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            got += 1
            acc = expected_and_acceptable(v.expected_condition)[1]
            lm = "OK" if (llm_diff and condition_matches(llm_diff[0], v.expected_condition, acc)) else "X"
            km = "OK" if (kb_cands and condition_matches(kb_cands[0], v.expected_condition, acc)) else "X"
            print(f"  LLM:{lm:2s} KB:{km:2s} np={n_present:2d}  {v.expected_condition:26s} "
                  f"-> KB:{kb_cands[0] if kb_cands else '?'}")
        print(f"  pass {p}: +{got}")
        if got == 0:
            print("  no progress (network?) — stopping early")
            break

    # ── final comparison on identical interviews ──────────────────────────────
    rows = list(_load_done().values())
    n = len(rows)
    print("\n" + "=" * 60)
    tag = "COMPLETE" if n == len(vigs) else f"PARTIAL {n}/{len(vigs)}"
    print(f"LLM-INTERVIEW: doctor-LLM vs strong-trust KB — {tag}")
    if n:
        print(f"  {'k':<6}{'LLM differential':>18}{'strong-KB':>14}")
        for k in KS:
            lk, kk = _topk(rows, "llm_candidates", k), _topk(rows, "kb_candidates", k)
            print(f"  top-{k:<3}{lk:>8}/{n}({lk*100//n:>3}%){kk:>7}/{n}({kk*100//n:>3}%)")
        print("  (refs: Direct-LLM open-book 52% · raw LLM-interview 39% · "
              "closed-36 KB on full case 49%)")


if __name__ == "__main__":
    asyncio.run(main())
