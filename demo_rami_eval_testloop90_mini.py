# -*- coding: utf-8 -*-
"""
demo_rami_eval_testloop90_mini.py
---------------------------------
ORIGINAL, UNMODIFIED Dr. Rami brain (demo_rami.brain.DrRami with its tools) run as a
FULL test-ordering consultation until the doctor is >90% confident:

  * blind patient simulator answers history questions from case_description (label-blind),
  * a THIRD model (test-result ORACLE) knows the true disease but never reveals it:
      - a test the disease does NOT affect  -> a normal / unremarkable logical result,
      - a test the disease DOES affect      -> a logical result reflecting the disease,
    reported in first person as the patient bringing results back (may name a specific
    marker/serology, never the diagnosis).
  * Dr. Rami keeps asking, updating its differential, and ordering discriminating tests
    until its top candidate's probability exceeds CONF_TARGET (90%), however long — then
    it commits a final diagnosis (save_visit). Generous safety caps prevent runaway loops.

Output: a per-disease table of the tests Dr. Rami ordered and its final diagnosis
(+ final confidence, turns, test rounds, correct?).

36-case DDXPlus non-emergent subset (one per pathology). gpt-4o-mini doctor/patient/oracle,
temp=0. DEMO / experiment — not thesis numbers.

    set OPENAI_API_KEY=...
    python demo_rami_eval_testloop90_mini.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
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

# isolate the demo DB BEFORE importing anything that reads cfg.DB_PATH
import demo_rami.config as cfg
cfg.DB_PATH = Path(tempfile.mkdtemp(prefix="rami_tl90_")) / "eval.db"
# doctor model (Rami brain reads cfg.LLM_MODEL at call time); override via env DOCTOR_MODEL
cfg.LLM_MODEL = os.environ.get("DOCTOR_MODEL", "gpt-4o-mini")
cfg.LLM_TEMPERATURE = 0.0          # reproducibility
_TAG = "mini" if cfg.LLM_MODEL == "gpt-4o-mini" else cfg.LLM_MODEL.replace("gpt-", "").replace(".", "")

import demo_rami.brain as brainmod
from demo_rami.brain import DrRami, SYSTEM_PROMPT
from demo_rami import db as demo_db
from app.evaluation.benchmarks import load_ddxplus, expected_and_acceptable
from app.evaluation.metrics import condition_matches

# silence the brain's internal panel/latency prints (thread-safe no-ops)
brainmod.print = lambda *a, **k: None
brainmod._panel = lambda *a, **k: None

DOCTOR_MODEL = cfg.LLM_MODEL
PATIENT_MODEL = "gpt-4o-mini"
ORACLE_MODEL = "gpt-4o-mini"
CONF_TARGET = 90          # keep going until top differential probability_percent > this
MAX_TURNS = 22            # safety cap (history + result turns)
MAX_TEST_ROUNDS = 6       # safety cap on distinct test-ordering rounds
WORKERS = int(os.environ.get("EVAL_WORKERS", "3"))          # gpt-4o: use 1 to stay under RPM
_CLIENT = OpenAI(max_retries=int(os.environ.get("LLM_MAX_RETRIES", "6")), timeout=120.0)
_lock = threading.Lock()

ROOT = Path(".").resolve()
CKPT = ROOT / f"demo_rami_testloop90_{_TAG}.jsonl"
OUT_TXT = ROOT / f"demo_rami_testloop90_{_TAG}_results.txt"


# ── blind history patient simulator ──────────────────────────────────────────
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


# ── test-result oracle (knows the true disease, never announces it) ───────────
ORACLE_SYSTEM = """\
You are a clinical test-result generator for a medical simulation. The patient TRULY
has this condition: {disease}.
Their history (symptoms already told to the doctor): {case}

When the doctor orders specific tests or investigations, output the results the patient
would actually receive, phrased in FIRST PERSON as the patient reporting them back to the
doctor (e.g. "I did the chest X-ray. The report says ...").

Rules:
- Results MUST be realistic and consistent with the true condition AND the history.
- A test that the true condition does NOT affect must come back NORMAL / unremarkable.
- A test that the true condition DOES affect must show the finding/values consistent with
  it (the logical effect of the disease on that test).
- Report ONLY what the ordered tests would show. Do NOT state the overall diagnosis and do
  NOT say "you have X" — report findings only (values, imaging descriptions, positive/
  negative markers) and let the doctor interpret. You MAY name the specific test or marker
  even if it resembles the condition name (e.g. a serology or PCR test), but never announce
  the diagnosis conclusion.
- Keep it to 1-4 short sentences. No advice.
"""


class TestOracle:
    def __init__(self, client: OpenAI, pathology: str, case: str) -> None:
        self._client = client
        self._sys = ORACLE_SYSTEM.format(disease=pathology, case=case.strip())

    def results_for(self, tests: list[str]) -> str:
        user = ("The doctor ordered these tests / investigations: " + "; ".join(tests)
                + ". Report the results the patient receives, in first person, realistically, "
                  "without announcing any diagnosis.")
        r = self._client.chat.completions.create(
            model=ORACLE_MODEL,
            messages=[{"role": "system", "content": self._sys},
                      {"role": "user", "content": user}],
            temperature=0.0, max_tokens=220)
        return (r.choices[0].message.content or "").strip() or "The results are unremarkable."


# ── seed: run the full history -> tests -> >90% -> final-diagnosis loop ─────────
CLINICAL_SEED = (
    "[TEST HARNESS] The patient has already been greeted, identified and registered, and the "
    "conversation language is English. Do NOT greet or ask about language, name, age or "
    "registration again. Start immediately by asking the chief complaint, then take a focused "
    "history ONE question at a time and keep calling update_differential with your ranked "
    "candidates AND a probability_percent for each. In THIS evaluation the patient CAN and WILL "
    "undergo tests: whenever history or prior results cannot push your leading candidate above "
    "90% confidence, call request_tests with the specific lab/imaging investigations that best "
    "discriminate between your current top candidates — the patient will return with the "
    "results. Interpret each result, update your differential and probabilities, and order MORE "
    "tests if still uncertain. Do NOT stop early: keep interviewing and testing until your top "
    "candidate's probability exceeds 90%. ONLY THEN commit to a SINGLE most-likely FINAL "
    "diagnosis by calling save_visit(final_diagnosis=...)."
)

FORCE_DECIDE = (
    "[TEST HARNESS] You have gathered enough information. In your next reply commit to your "
    "single most likely FINAL diagnosis and call save_visit(final_diagnosis=...). Do not order "
    "more tests."
)


def _final_dx(brain: DrRami) -> str | None:
    for m in reversed(brain._messages):
        if m.get("role") == "assistant" and m.get("tool_calls"):
            for tc in m["tool_calls"]:
                if tc["function"]["name"] == "save_visit":
                    try:
                        args = json.loads(tc["function"]["arguments"] or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    if args.get("final_diagnosis"):
                        return args["final_diagnosis"]
    return None


def _top1(brain: DrRami) -> str | None:
    return brain.differential[0]["name"] if brain.differential else None


def _top_conf(brain: DrRami) -> float:
    if not brain.differential:
        return 0.0
    try:
        return float(brain.differential[0].get("probability_percent", 0) or 0)
    except (TypeError, ValueError):
        return 0.0


def _top3(brain: DrRami):
    return [(d.get("name", "?"), round(float(d.get("probability_percent", 0) or 0)))
            for d in (brain.differential or [])[:3]]


def run_case(vig) -> dict:
    client = _CLIENT
    case = vig.case_description or f"You came to the doctor because: {vig.chief_complaint}"
    patient = PatientSim(client, case)
    oracle = TestOracle(client, vig.expected_condition, case)

    brain = DrRami(client)
    brain.language = "en"
    brain._messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "system", "content": CLINICAL_SEED},
    ]

    before_top1: str | None = None
    prev_tests: set[str] = set()
    test_rounds = 0
    turns = 0
    forced = False
    try:
        doctor_line = brain._run()
        while turns < MAX_TURNS and not brain.ended:
            current = set(brain.tests_requested)
            new_tests = current - prev_tests
            if new_tests:
                if before_top1 is None:            # snapshot history-only lead at first order
                    before_top1 = _top1(brain)
                test_rounds += 1
                patient_line = oracle.results_for(sorted(new_tests))
                prev_tests = current
            else:
                patient_line = patient.respond(doctor_line)

            # stop conditions (checked AFTER the doctor has a current differential)
            if not forced and (_top_conf(brain) > CONF_TARGET) and brain.differential:
                # confident enough -> nudge it to commit if it hasn't already
                brain._messages.append({"role": "system", "content": FORCE_DECIDE})
                forced = True
            if not forced and (test_rounds >= MAX_TEST_ROUNDS or turns >= MAX_TURNS - 2):
                brain._messages.append({"role": "system", "content": FORCE_DECIDE})
                forced = True

            doctor_line = brain.user_says(patient_line)
            turns += 1
    except Exception as exc:  # noqa: BLE001
        return {"id": vig.id, "expected": vig.expected_condition, "error": repr(exc),
                "turns": turns, "test_rounds": test_rounds, "tests": sorted(prev_tests),
                "final": None, "final_conf": 0, "top3": [], "ok": False}

    final = _final_dx(brain) or _top1(brain)
    if before_top1 is None:
        before_top1 = _top1(brain)
    return {
        "id": vig.id, "expected": vig.expected_condition,
        "before": before_top1, "final": final, "final_conf": round(_top_conf(brain)),
        "ok": condition_matches(final or "", *expected_and_acceptable(vig.expected_condition)),
        "turns": turns, "test_rounds": test_rounds, "tests": sorted(prev_tests),
        "top3": _top3(brain),
    }


# ── checkpointing + robust two-phase run ──────────────────────────────────────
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


def _flag(ok: bool) -> str:
    return "✓" if ok else "✗"


def main() -> None:
    demo_db.init_db()
    print(f"demo DB (isolated): {cfg.DB_PATH}")
    vigs = load_ddxplus("ddxplus", per_pathology=1, seed=0, non_emergent_only=True)
    print(f"{len(vigs)} cases | doctor={DOCTOR_MODEL} patient={PATIENT_MODEL} "
          f"oracle={ORACLE_MODEL} | test-loop until >{CONF_TARGET}% conf\n", flush=True)

    done = load_ckpt()
    todo = [v for v in vigs if v.expected_condition not in done]

    if todo:
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            futs = {}
            for v in todo:
                futs[ex.submit(run_case, v)] = v
                time.sleep(0.5)
            for fut in as_completed(futs):
                r = fut.result()
                append_ckpt(r)
                if not r.get("error"):
                    done[r["expected"]] = r
                with _lock:
                    if r.get("error"):
                        print(f"  ER  {r['expected'][:26]:<26} {r['error'][:40]}", flush=True)
                    else:
                        print(f"  {_flag(r['ok'])} {r['final_conf']:>3}%  "
                              f"{r['expected'][:24]:<24} -> {str(r['final'])[:26]:<26} "
                              f"({r['test_rounds']}tr/{r['turns']}t)", flush=True)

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
            print(f"   done {v.expected_condition[:26]:<26} {_flag(r.get('ok'))}", flush=True)

    # ── report ──
    results = [done[v.expected_condition] for v in vigs]
    n = len(results)
    scored = [r for r in results if not r.get("error")]
    ns = len(scored) or 1
    ok = sum(r.get("ok") for r in scored)
    errs = sum(1 for r in results if r.get("error"))
    reached = sum(1 for r in scored if r.get("final_conf", 0) > CONF_TARGET)
    mean_tr = sum(r.get("test_rounds", 0) for r in scored) / ns
    mean_turns = sum(r.get("turns", 0) for r in scored) / ns

    L = []
    L.append("=" * 90)
    L.append("  Dr. Rami DEMO (original brain) — test-ordering consultation until >90% confidence")
    L.append(f"  doctor={DOCTOR_MODEL}  patient={PATIENT_MODEL}  oracle={ORACLE_MODEL}  temp=0")
    L.append("  36-case DDXPlus non-emergent subset — third model generates realistic test results")
    L.append("-" * 90)
    L.append(f"  cases={n}  scored={len(scored)}  errors={errs}")
    L.append(f"  FINAL top-1 (final diagnosis correct) = {ok}/{len(scored)}  ({ok/ns:.0%})")
    L.append(f"  reached >{CONF_TARGET}% confidence: {reached}/{len(scored)}   "
             f"mean test-rounds={mean_tr:.1f}   mean turns={mean_turns:.1f}")
    L.append("=" * 90)
    L.append("")
    L.append("  PER-DISEASE: tests ordered + final diagnosis")
    L.append("=" * 90)
    for r in results:
        if r.get("error"):
            L.append(f"[ER] {r['expected']}: {r['error'][:60]}")
            L.append("-" * 90)
            continue
        L.append(f"[{_flag(r['ok'])}] {r['expected']}   "
                 f"(final {r['final_conf']}% conf, {r['test_rounds']} test-rounds, "
                 f"{r['turns']} turns)")
        L.append(f"     final diagnosis : {r['final']}")
        top3 = ", ".join(f"{nm} {pc}%" for nm, pc in r.get("top3", []))
        L.append(f"     final top-3     : {top3 or '-'}")
        tests = r.get("tests", [])
        if tests:
            L.append(f"     tests ordered   : {'; '.join(tests)}")
        else:
            L.append("     tests ordered   : (none)")
        L.append("-" * 90)
    report = "\n".join(L)
    print("\n" + report)
    OUT_TXT.write_text(report + "\n", encoding="utf-8")
    print(f"\nSaved: {OUT_TXT.name} , {CKPT.name}", flush=True)


if __name__ == "__main__":
    main()
