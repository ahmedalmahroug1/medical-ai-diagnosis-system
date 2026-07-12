# -*- coding: utf-8 -*-
"""
raw_llm_interview_mini.py
-------------------------
BARE gpt-4o-mini doing a CONVERSATIONAL (interview) diagnosis — no tools, no
persona, no CDSS system, no RAG. This is the project's own "raw LLM interview"
baseline (prompts copied verbatim from run_eval_suite.py: _DOCTOR_SYS /
_DIAGNOSE_SYS), run on the SAME 36-case DDXPlus non-emergent subset and with the
SAME blind patient simulator used by demo_rami_eval_topk_mini.py.

Only ONE thing differs from the Dr. Rami run: the doctor is a plain LLM interview
(ask one question at a time, then output a ranked differential as JSON) instead of
Dr. Rami's tool-driven persona. So the comparison isolates the persona+tools.

Reproducibility: doctor + patient at temperature 0, up to 8 questions (matches the
Rami run's max_turns=8).

    set OPENAI_API_KEY=...
    python raw_llm_interview_mini.py
"""
from __future__ import annotations

import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

from openai import OpenAI

from app.evaluation.benchmarks import load_ddxplus, expected_and_acceptable
from app.evaluation.metrics import condition_matches

DOCTOR_MODEL = "gpt-4o-mini"
PATIENT_MODEL = "gpt-4o-mini"
MAX_INTERVIEW = 8
WORKERS = 3
_CLIENT = OpenAI(max_retries=6, timeout=90.0)
_lock = threading.Lock()

ROOT = Path(".").resolve()
CKPT = ROOT / "raw_llm_interview_mini.jsonl"
OUT_TXT = ROOT / "raw_llm_interview_mini_results.txt"

# ── doctor prompts: VERBATIM from run_eval_suite.py (the project's raw baseline) ──
_DOCTOR_SYS = (
    "You are an expert physician conducting a focused diagnostic interview with a "
    "patient. Ask ONE clear question at a time, in plain language, to narrow the "
    "diagnosis. Start by asking the patient to describe ALL their symptoms, then take "
    "a brief history (ongoing conditions, medications, allergies), then ask the single "
    "most discriminating question. Reply with ONLY your next question. When you have "
    "enough to commit to a differential (or after about "
    f"{MAX_INTERVIEW} questions), reply with exactly the single word DIAGNOSE."
)
_DIAGNOSE_SYS = (
    "You are an expert physician. From the interview transcript, give your ranked "
    "differential diagnosis: most likely first, up to 10 specific condition names "
    '(not categories). Return ONLY JSON: {"differential": ["...", "..."]}.'
)

# ── blind history patient simulator — IDENTICAL to demo_rami_eval_topk_mini.py ──
PATIENT_SYSTEM = """\
You are role-playing a PATIENT talking to a doctor during a medical consultation.

Your situation — everything that is true about you. Answer ONLY from this; it is
all you know about your own body:
{case}

How to respond:
- Speak in the first person, the way an ordinary person would — no medical terms.
- Answer ONLY the question the doctor just asked. Keep it to 1-3 short sentences.
- Never state, name, or guess what condition or diagnosis you might have.
- If the doctor asks about something not in your situation, say you haven't noticed
  it or aren't sure. Do NOT invent new symptoms.
- Stay consistent with what you already told the doctor. Do not ask questions.
"""


class PatientSim:
    def __init__(self, client: OpenAI, case: str) -> None:
        self._client = client
        self._sys = PATIENT_SYSTEM.format(case=case.strip())
        self._history: list[dict] = []

    def respond(self, doctor_line: str) -> str:
        msgs = [{"role": "system", "content": self._sys}, *self._history,
                {"role": "user", "content": doctor_line}]
        r = self._client.chat.completions.create(
            model=PATIENT_MODEL, messages=msgs, temperature=0.0, max_tokens=120)
        reply = (r.choices[0].message.content or "").strip() or "I'm not sure."
        self._history.append({"role": "user", "content": doctor_line})
        self._history.append({"role": "assistant", "content": reply})
        return reply


def _doctor_ask(transcript: str) -> str:
    r = _CLIENT.chat.completions.create(
        model=DOCTOR_MODEL, temperature=0.0, max_tokens=120,
        messages=[{"role": "system", "content": _DOCTOR_SYS},
                  {"role": "user", "content": transcript
                   + "\nDoctor (your next question, or DIAGNOSE if ready):"}])
    return (r.choices[0].message.content or "").strip()


def _doctor_diagnose(transcript: str) -> list[str]:
    r = _CLIENT.chat.completions.create(
        model=DOCTOR_MODEL, temperature=0.0, max_tokens=300,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": _DIAGNOSE_SYS},
                  {"role": "user", "content": transcript
                   + "\nGive your ranked differential as JSON."}])
    raw = (r.choices[0].message.content or "").strip()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.S)
        data = json.loads(m.group(0)) if m else {}
    diff = data.get("differential") or data.get("diagnoses") or []
    return [str(d).strip() for d in diff if str(d).strip()][:10]


def _ranked_dedup(names: list[str]) -> list[str]:
    out: list[str] = []
    for n in names:
        if n and not any(condition_matches(n, e) for e in out):
            out.append(n)
    return out


def _topk_rank(names: list[str], expected: str, acceptable: tuple[str, ...]) -> int:
    for i, cand in enumerate(names, 1):
        if condition_matches(cand, expected, acceptable):
            return i
    return 0


def run_case(vig) -> dict:
    case = vig.case_description or f"You came to the doctor because: {vig.chief_complaint}"
    patient = PatientSim(_CLIENT, case)
    transcript = "Patient: I haven't been feeling well and wanted to get checked.\n"
    turns = 0
    try:
        for turn in range(MAX_INTERVIEW):
            q = _doctor_ask(transcript)
            if q.upper().startswith("DIAGNOSE"):
                break
            transcript += f"Doctor: {q}\n"
            ans = patient.respond(q)
            turns += 1
            if not ans:
                break
            transcript += f"Patient: {ans}\n"
        names = _ranked_dedup(_doctor_diagnose(transcript))
    except Exception as exc:  # noqa: BLE001
        return {"id": vig.id, "expected": vig.expected_condition, "error": repr(exc),
                "turns": turns, "rank": 0, "ranked": []}

    expected, acceptable = expected_and_acceptable(vig.expected_condition)
    rank = _topk_rank(names, expected, acceptable)
    return {"id": vig.id, "expected": vig.expected_condition,
            "turns": turns, "rank": rank, "ranked": names[:10]}


# ── checkpointing + report ────────────────────────────────────────────────────
def load_ckpt() -> dict:
    done = {}
    if CKPT.exists():
        for line in CKPT.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                done[r["expected"]] = r
    return {k: v for k, v in done.items() if not v.get("error")}


def append_ckpt(r: dict) -> None:
    with _lock, CKPT.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def _hit(rank: int, k: int) -> bool:
    return 1 <= rank <= k


def main() -> None:
    vigs = load_ddxplus("ddxplus", per_pathology=1, seed=0, non_emergent_only=True)
    print(f"{len(vigs)} cases | BARE doctor={DOCTOR_MODEL} patient={PATIENT_MODEL} "
          f"temp=0 max_q={MAX_INTERVIEW} | conversational, no tools/persona\n", flush=True)

    done = load_ckpt()
    todo = [v for v in vigs if v.expected_condition not in done]

    if todo:
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            futs = {}
            for v in todo:
                futs[ex.submit(run_case, v)] = v
                time.sleep(0.3)
            for fut in as_completed(futs):
                r = fut.result()
                append_ckpt(r)
                if not r.get("error"):
                    done[r["expected"]] = r
                with _lock:
                    if r.get("error"):
                        print(f"  ER  {r['expected'][:26]:<26} {r['error'][:44]}", flush=True)
                    else:
                        rk = r["rank"]
                        print(f"  {('@'+str(rk)) if rk else 'miss':>5}  {r['expected'][:26]:<26} "
                              f"{(r['ranked'][0] if r['ranked'] else '-')[:34]}", flush=True)

    missing = [v for v in vigs if v.expected_condition not in done]
    if missing:
        print(f"\nphase 2: sequential retry of {len(missing)} case(s) ...", flush=True)
        for v in missing:
            r = {"error": "init"}
            for attempt in range(4):
                r = run_case(v)
                if not r.get("error"):
                    break
                time.sleep(15 * (attempt + 1))
            append_ckpt(r)
            done[v.expected_condition] = r
            rk = r.get("rank", 0)
            print(f"   done {v.expected_condition[:26]:<26} {('@'+str(rk)) if rk else 'miss'}",
                  flush=True)

    results = [done[v.expected_condition] for v in vigs]
    n = len(results)
    errs = sum(1 for r in results if r.get("error"))
    scored = [r for r in results if not r.get("error")]
    ns = len(scored) or 1
    t1 = sum(_hit(r["rank"], 1) for r in scored)
    t3 = sum(_hit(r["rank"], 3) for r in scored)
    t5 = sum(_hit(r["rank"], 5) for r in scored)
    t10 = sum(_hit(r["rank"], 10) for r in scored)

    L = []
    L.append("=" * 82)
    L.append("  BARE gpt-4o-mini — CONVERSATIONAL (interview) top-k accuracy (no tools/persona)")
    L.append(f"  doctor={DOCTOR_MODEL}  patient={PATIENT_MODEL}  temp=0  max_q={MAX_INTERVIEW}")
    L.append("  one case per DDXPlus non-emergent pathology (36-case subset) — same cases as Rami")
    L.append("-" * 82)
    L.append(f"  cases={n}  scored={len(scored)}  errors={errs}")
    L.append(f"  top-1  = {t1}/{len(scored)}  ({t1/ns:.0%})")
    L.append(f"  top-3  = {t3}/{len(scored)}  ({t3/ns:.0%})")
    L.append(f"  top-5  = {t5}/{len(scored)}  ({t5/ns:.0%})")
    L.append(f"  top-10 = {t10}/{len(scored)}  ({t10/ns:.0%})")
    L.append("=" * 82)
    L.append("")
    L.append(f"{'expected condition':<30}{'rank':>5}   first prediction")
    L.append("-" * 82)
    for r in results:
        if r.get("error"):
            L.append(f"{r['expected'][:29]:<30}{'ER':>5}   {r['error'][:40]}")
            continue
        rk = r["rank"]
        L.append(f"{r['expected'][:29]:<30}{('@'+str(rk)) if rk else '·':>5}   "
                 f"{(r['ranked'][0] if r['ranked'] else '-')[:44]}")
    report = "\n".join(L)
    print("\n" + report)
    OUT_TXT.write_text(report + "\n", encoding="utf-8")
    print(f"\nSaved: {OUT_TXT.name} , {CKPT.name}", flush=True)


if __name__ == "__main__":
    main()
