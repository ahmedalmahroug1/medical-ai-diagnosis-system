"""
run_infermedica_interactive.py
------------------------------
Infermedica in its NATIVE interactive mode (it asks follow-up questions), driven by
the SAME LLM patient simulator that answers our own Full System's interview — so the
comparison is fair: identical simulated patient, identical hidden case, two different
diagnostic engines.

Per case:
  1. POST /parse on the presenting complaint -> initial evidence.
  2. Loop: POST /diagnosis -> {conditions, question, should_stop}. While not stopped
     and a question is returned, answer each item by asking the LLM patient-oracle
     (PRESENT / ABSENT / UNKNOWN from the hidden case_description), append as evidence,
     and continue — capped at MAX_QUESTIONS to bound cost.
  3. Read the final ranked conditions -> top-1/3/5/10.

Credentials + model from env:
    set INFERMEDICA_APP_ID=...
    set INFERMEDICA_APP_KEY=...
    set OPENAI_API_KEY=...
    set PYTHONUTF8=1
    python run_infermedica_interactive.py            # all adult cases
    python run_infermedica_interactive.py --probe     # 1 case, verbose
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import uuid
from pathlib import Path

import httpx

sys.path.insert(0, ".")

from app.evaluation.benchmarks import load_ddxplus, expected_and_acceptable
from app.evaluation.metrics import condition_matches
from app.llm.base import ModelTier
from app.llm.factory import make_gateway

BASE = "https://api.infermedica.com/v3"
KS = (1, 3, 5, 10)
DDXPLUS_DIR = os.environ.get("DDXPLUS_DIR", "ddxplus")
APP_ID = os.environ.get("INFERMEDICA_APP_ID", "")
APP_KEY = os.environ.get("INFERMEDICA_APP_KEY", "")
MAX_QUESTIONS = 20          # cap follow-up turns (Infermedica usually stops sooner)
ORACLE_MODEL = "gpt-4o-mini"

# ── naturalize DDXPlus Q&A -> patient statements (for the initial /parse) ──────
_Q_LEADINS = [
    (r"^have you had ", "I have had "), (r"^have you been ", "I have been "),
    (r"^have you ", "I have "), (r"^do you have ", "I have "),
    (r"^do you feel ", "I feel "), (r"^do you ", "I "), (r"^did you ", "I "),
    (r"^are you ", "I am "), (r"^is your ", "My "), (r"^was your ", "My "),
    (r"^were you ", "I was "), (r"^is the ", "The "),
]


def _q_to_statement(q: str) -> str:
    q = q.rstrip("?").strip()
    for pat, rep in _Q_LEADINS:
        if re.match(pat, q, re.I):
            return re.sub(pat, rep, q, count=1, flags=re.I).strip() + "."
    return q + "."


def _naturalize(text: str) -> str:
    out = []
    for m in re.finditer(r"([^.?!]*\?)\s*(Yes|No|Y|N)\b", text):
        if m.group(2).lower() in ("yes", "y"):
            out.append(_q_to_statement(m.group(1).strip()))
    return " ".join(s for s in out if s)


def _age_sex(v) -> tuple[dict, str]:
    return ({"value": v.age if v.age is not None else 30, "unit": "year"},
            v.sex.value if v.sex.value in ("male", "female") else "male")


def _headers() -> dict:
    return {"App-Id": APP_ID, "App-Key": APP_KEY, "Content-Type": "application/json",
            "Dev-Mode": "true", "Interview-Id": str(uuid.uuid4())}


# ── LLM patient oracle: PRESENT / ABSENT / UNKNOWN from the hidden case ────────
_ORACLE_SYS = (
    "You are role-playing a PATIENT. Everything true about your body is below; it is "
    "all you know:\n{case}\n\n"
    "The doctor asks whether ONE specific symptom or finding applies to you. Answer "
    "with EXACTLY one word:\n"
    "PRESENT  = yes, you have it / it is true for you;\n"
    "ABSENT   = no, you do not have it;\n"
    "UNKNOWN  = it is not described above, or you are unsure.\n"
    "Do not explain. One word only."
)


async def oracle(gw, case: str, item_name: str) -> str:
    try:
        raw = await gw.complete_text(
            system=_ORACLE_SYS.format(case=case),
            user=f'Does this apply to you: "{item_name}"?',
            model=ModelTier.FAST,
        )
    except Exception:  # noqa: BLE001
        return "unknown"
    w = (raw or "").strip().lower()
    if w.startswith("present"):
        return "present"
    if w.startswith("absent"):
        return "absent"
    return "unknown"


def topk_hit(cands, expected, acc, k) -> bool:
    return any(condition_matches(c, expected, acc) for c in (cands or [])[:k])


async def run_case(client: httpx.AsyncClient, gw, v, verbose: bool) -> dict:
    age, sex = _age_sex(v)
    case = (v.case_description or v.chief_complaint or "").strip()

    # 1) initial evidence from the presenting complaint
    init_text = _naturalize(v.chief_complaint or "") or (v.chief_complaint or "")
    pr = await client.post(f"{BASE}/parse", headers=_headers(),
                           json={"text": init_text[:2000], "age": age, "sex": sex})
    pr.raise_for_status()
    evidence = [{"id": m["id"], "choice_id": m.get("choice_id", "present"), "source": "initial"}
                for m in pr.json().get("mentions", []) if m.get("id")]
    if not evidence:  # Infermedica needs a starting point; seed from the fuller text
        pr2 = await client.post(f"{BASE}/parse", headers=_headers(),
                                json={"text": _naturalize(case)[:2000], "age": age, "sex": sex})
        evidence = [{"id": m["id"], "choice_id": m.get("choice_id", "present"), "source": "initial"}
                    for m in pr2.json().get("mentions", [])[:3] if m.get("id")]

    conditions: list[str] = []
    n_q = 0
    for _ in range(MAX_QUESTIONS):
        dg = await client.post(f"{BASE}/diagnosis", headers=_headers(),
                               json={"sex": sex, "age": age, "evidence": evidence,
                                     "extras": {"disable_groups": True}})
        dg.raise_for_status()
        data = dg.json()
        conditions = [(c.get("common_name") or c.get("name") or "").strip()
                      for c in data.get("conditions", []) if c]
        q = data.get("question")
        if data.get("should_stop") or not q:
            break
        items = q.get("items", [])
        if not items:
            break
        # answer every item of the question via the patient-oracle (concurrently)
        answers = await asyncio.gather(*(oracle(gw, case, it.get("name", "")) for it in items))
        for it, ans in zip(items, answers):
            evidence.append({"id": it["id"], "choice_id": ans})
        n_q += 1
        if verbose:
            print(f"   Q{n_q} [{q.get('type')}] {q.get('text','')[:70]}")
            for it, ans in zip(items, answers):
                print(f"       - {it.get('name','')[:48]:48s} -> {ans}")

    return {"id": v.id, "expected": v.expected_condition,
            "candidates": conditions[:10], "n_questions": n_q}


async def main() -> None:
    probe = "--probe" in sys.argv
    if not APP_ID or not APP_KEY:
        print("ERROR: set INFERMEDICA_APP_ID and INFERMEDICA_APP_KEY.")
        raise SystemExit(2)

    vigs = load_ddxplus(DDXPLUS_DIR, per_pathology=1, seed=0, non_emergent_only=True)
    if probe:
        vigs = [v for v in vigs if v.age and v.age >= 25][:1]
    total = len(vigs)
    out = Path("infermedica_interactive_results.jsonl")
    out.write_text("", encoding="utf-8")

    gw = make_gateway(models={ModelTier.FAST: ORACLE_MODEL, ModelTier.REASONING: ORACLE_MODEL})
    print(f"Infermedica INTERACTIVE (LLM patient answers its questions) — {total} cases")
    print("=" * 74)

    rows, excluded = [], 0
    async with httpx.AsyncClient(timeout=60.0) as client:
        for i, v in enumerate(vigs, 1):
            expected = v.expected_condition
            acc = expected_and_acceptable(expected)[1]
            try:
                row = await run_case(client, gw, v, verbose=probe)
                for k in KS:
                    row[f"top{k}"] = topk_hit(row["candidates"], expected, acc, k)
                mark = "OK" if row["top1"] else ("t3" if row["top3"] else
                       ("t5" if row["top5"] else ("t10" if row["top10"] else "X ")))
                print(f"[{i:02d}/{total}] {mark}  {expected:32s} -> "
                      f"{row['candidates'][0] if row['candidates'] else '?'}  ({row['n_questions']}q)")
            except httpx.HTTPStatusError as e:
                body = e.response.text[:160]
                if "pediatrics" in body.lower() or "age value out of range" in body.lower():
                    excluded += 1
                    print(f"[{i:02d}/{total}] SKIP {expected} (pediatric/age, {v.age})")
                    row = {"id": v.id, "expected": expected, "excluded": True, "error": body}
                else:
                    print(f"[{i:02d}/{total}] ERR {expected}: {e.response.status_code} {body}")
                    row = {"id": v.id, "expected": expected, "error": body}
                    for k in KS:
                        row[f"top{k}"] = False
            except Exception as e:  # noqa: BLE001
                print(f"[{i:02d}/{total}] ERR {expected}: {e}")
                row = {"id": v.id, "expected": expected, "error": str(e)[:160]}
                for k in KS:
                    row[f"top{k}"] = False
            rows.append(row)
            with out.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    try:
        await gw.aclose()
    except Exception:  # noqa: BLE001 - teardown only; results already written
        pass
    if probe:
        return
    evaluated = [r for r in rows if not r.get("excluded")]
    n = len(evaluated) or 1
    hits = {k: sum(1 for r in evaluated if r.get(f"top{k}")) for k in KS}
    avg_q = sum(r.get("n_questions", 0) for r in evaluated) / n
    print("\n" + "=" * 74)
    print(f"INFERMEDICA INTERACTIVE — {len(evaluated)} adult cases "
          f"({excluded} excluded) | avg {avg_q:.1f} questions/case")
    print("=" * 74)
    lines = [f"{'Metric':<8} {'Hits':>8} {'Accuracy':>10}"]
    for k in KS:
        lines.append(f"top-{k:<5} {hits[k]:>4}/{len(evaluated)}   {hits[k]*100//n:>6}%")
    text = "\n".join(lines)
    print(text)
    Path("infermedica_interactive_results.txt").write_text(text + "\n", encoding="utf-8")
    print("\nSaved infermedica_interactive_results.jsonl + .txt")


if __name__ == "__main__":
    asyncio.run(main())
