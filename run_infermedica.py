"""
run_infermedica.py
------------------
Baseline: test the Infermedica clinical API on the DDXPlus set, "direct/open-book"
(all symptoms at once, non-interactive) — the same setup as the Direct-LLM test, so
it lands in the same top-k comparison table.

Pipeline per case:
  1. POST /parse   — free symptom text (+ age/sex) -> Infermedica evidence IDs.
  2. POST /diagnosis (once, non-interactive) -> ranked conditions with probabilities.
  3. Map condition names -> DDXPlus labels via condition_matches + the synonym table,
     score top-1/3/5/10.

Credentials are read from the environment (never hard-coded):
    set INFERMEDICA_APP_ID=...
    set INFERMEDICA_APP_KEY=...
    set PYTHONUTF8=1
    python run_infermedica.py            # all 36 cases
    python run_infermedica.py --probe    # 1 case, verbose (verify API response shapes)
"""
from __future__ import annotations

import json
import os
import sys
import time
import uuid
from pathlib import Path

import httpx

sys.path.insert(0, ".")

from app.evaluation.benchmarks import load_ddxplus, expected_and_acceptable
from app.evaluation.metrics import condition_matches

BASE = "https://api.infermedica.com/v3"
KS = (1, 3, 5, 10)
DDXPLUS_DIR = os.environ.get("DDXPLUS_DIR", "ddxplus")
APP_ID = os.environ.get("INFERMEDICA_APP_ID", "")
APP_KEY = os.environ.get("INFERMEDICA_APP_KEY", "")


def _headers(interview_id: str) -> dict:
    return {
        "App-Id": APP_ID,
        "App-Key": APP_KEY,
        "Content-Type": "application/json",
        "Dev-Mode": "true",            # flag as testing, not production traffic
        "Interview-Id": interview_id,
    }


def _age_sex(v) -> tuple[dict, str]:
    age = {"value": v.age if v.age is not None else 30, "unit": "year"}
    sex = v.sex.value if v.sex.value in ("male", "female") else "male"
    return age, sex


import re

# DDXPlus stores symptoms as "Question? Yes/No" pairs, but Infermedica's /parse
# expects patient narrative ("I have a cough"). Convert affirmed questions into
# first-person statements so /parse can actually extract the evidence — without
# this, /parse finds ~1 symptom and the diagnosis is meaningless.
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
    """Turn every '....<question>? Yes' into a first-person statement; drop the
    'No' answers. `[^.?!]*\\?` keeps each question to the sentence before the '?'."""
    out = []
    for m in re.finditer(r"([^.?!]*\?)\s*(Yes|No|Y|N)\b", text):
        if m.group(2).lower() in ("yes", "y"):
            out.append(_q_to_statement(m.group(1).strip()))
    return " ".join(s for s in out if s)


def _symptom_text(v) -> str:
    """The patient-facing symptom material we hand to /parse (naturalized)."""
    raw = ((v.chief_complaint or "") + " " + (v.case_description or "")).strip()
    nat = _naturalize(raw)
    return nat or raw


def parse_evidence(client: httpx.Client, v) -> list[dict]:
    age, sex = _age_sex(v)
    body = {"text": _symptom_text(v)[:4000], "age": age, "sex": sex,
            "include_tokens": False}
    r = client.post(f"{BASE}/parse", headers=_headers(str(uuid.uuid4())), json=body)
    r.raise_for_status()
    mentions = r.json().get("mentions", [])
    return [
        {"id": m["id"], "choice_id": m.get("choice_id", "present"), "source": "initial"}
        for m in mentions if m.get("id")
    ]


def diagnose(client: httpx.Client, v, evidence: list[dict]) -> list[str]:
    age, sex = _age_sex(v)
    body = {"sex": sex, "age": age, "evidence": evidence,
            "extras": {"disable_groups": True, "enable_explanations": False}}
    r = client.post(f"{BASE}/diagnosis", headers=_headers(str(uuid.uuid4())), json=body)
    r.raise_for_status()
    conds = r.json().get("conditions", [])
    # already ranked by probability (desc); prefer the lay name
    return [(c.get("common_name") or c.get("name") or "").strip() for c in conds if c]


def topk_hit(candidates: list[str], expected: str, acceptable: tuple, k: int) -> int:
    for i, cand in enumerate(candidates[:k], 1):
        if condition_matches(cand, expected, acceptable):
            return i
    return 0


def main() -> None:
    probe = "--probe" in sys.argv
    if not APP_ID or not APP_KEY:
        print("ERROR: set INFERMEDICA_APP_ID and INFERMEDICA_APP_KEY in the environment.")
        raise SystemExit(2)

    vigs = load_ddxplus(DDXPLUS_DIR, per_pathology=1, seed=0, non_emergent_only=True)
    if probe:
        vigs = vigs[:1]
    total = len(vigs)
    out = Path("infermedica_results.jsonl")
    out.write_text("", encoding="utf-8")

    print(f"Infermedica direct test — {total} DDXPlus cases (per_pathology=1)")
    print("=" * 72)

    rows = []
    excluded = 0  # pediatric cases the plan rejects — not testable, excluded from denominator
    with httpx.Client(timeout=60.0) as client:
        for i, v in enumerate(vigs, 1):
            expected = v.expected_condition
            acceptable = expected_and_acceptable(expected)[1]
            try:
                evidence = parse_evidence(client, v)
                candidates = diagnose(client, v, evidence)
                if probe:
                    print(f"  parsed evidence ({len(evidence)}): {evidence[:6]}")
                    print(f"  conditions: {candidates}")
                row = {"n": i, "id": v.id, "expected": expected,
                       "candidates": candidates[:10], "n_evidence": len(evidence)}
                for k in KS:
                    row[f"top{k}"] = topk_hit(candidates, expected, acceptable, k) > 0
                mark = "OK" if row["top1"] else ("t3" if row["top3"] else
                       ("t5" if row["top5"] else ("t10" if row["top10"] else "X ")))
                print(f"[{i:02d}/{total}] {mark}  {expected:34s} -> {candidates[0] if candidates else '?'}")
            except httpx.HTTPStatusError as e:
                body = e.response.text[:200]
                if "pediatrics" in body.lower():
                    excluded += 1
                    print(f"[{i:02d}/{total}] SKIP {expected} (pediatric, age {v.age} — not in plan)")
                    row = {"n": i, "id": v.id, "expected": expected, "excluded": True,
                           "error": body}
                else:
                    print(f"[{i:02d}/{total}] ERR {expected}: {e.response.status_code} {body}")
                    row = {"n": i, "id": v.id, "expected": expected,
                           "error": f"{e.response.status_code} {body}"}
                    for k in KS:
                        row[f"top{k}"] = False
            except Exception as e:  # noqa: BLE001
                print(f"[{i:02d}/{total}] ERR {expected}: {e}")
                row = {"n": i, "id": v.id, "expected": expected, "error": str(e)[:200]}
                for k in KS:
                    row[f"top{k}"] = False

            rows.append(row)
            with out.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            time.sleep(0.4)  # be gentle with the API rate limit

    if probe:
        return
    # Score over EVALUATED (non-excluded) cases only; pediatric cases the plan can't
    # take are reported separately so the denominator is honest.
    evaluated = [r for r in rows if not r.get("excluded")]
    ev_n = len(evaluated) or 1
    hits = {k: sum(1 for r in evaluated if r.get(f"top{k}")) for k in KS}
    print("\n" + "=" * 72)
    print(f"INFERMEDICA DIRECT — {len(evaluated)} adult cases evaluated "
          f"({excluded} pediatric excluded, {total} total, DDXPlus per_pathology=1)")
    print("=" * 72)
    lines = [f"{'Metric':<8} {'Hits':>8} {'Accuracy':>10}"]
    for k in KS:
        lines.append(f"top-{k:<5} {hits[k]:>4}/{len(evaluated)}   {hits[k]*100//ev_n:>6}%")
    text = "\n".join(lines)
    print(text)
    Path("infermedica_results.txt").write_text(text + "\n", encoding="utf-8")
    print("\nSaved infermedica_results.jsonl + infermedica_results.txt")


if __name__ == "__main__":
    main()
