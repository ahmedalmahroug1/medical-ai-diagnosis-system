# -*- coding: utf-8 -*-
"""
demo_rami_eval_testloop.py
--------------------------
Test-loop diagnostic eval of the demo "Dr. Rami" brain: instead of scoring the
differential from history alone, Dr. Rami keeps ORDERING tests/investigations, a
test-result ORACLE (which knows the true disease) reports realistic results back as
the patient, and Rami converges to a FINAL diagnosis.

Run on the 10 pathologies that failed history-only (top-k run), with a BEFORE/AFTER
comparison: history-only top-1 vs final-diagnosis top-1 after the test loop.

  * Patient simulator is BLIND to the label (answers history from case_description).
  * Test oracle KNOWS the label and returns realistic findings for the ordered tests
    only, WITHOUT stating the diagnosis (it may name a marker/serology test).
  * The demo brain (demo_rami.brain.DrRami) is used UNCHANGED — it already has the
    request_tests + save_visit tools and a prompt describing this flow.

DEMO ONLY — not thesis numbers.

    set OPENAI_API_KEY=...
    python demo_rami_eval_testloop.py
"""
from __future__ import annotations

import json
import re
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
cfg.DB_PATH = Path(tempfile.mkdtemp(prefix="rami_eval_")) / "eval.db"

import demo_rami.brain as brainmod
from demo_rami.brain import DrRami, SYSTEM_PROMPT
from demo_rami import db as demo_db
from app.evaluation.benchmarks import load_ddxplus

# silence the brain's internal panel/latency prints (thread-safe no-ops)
brainmod.print = lambda *a, **k: None
brainmod._panel = lambda *a, **k: None

DOCTOR_MODEL = "gpt-4o"
PATIENT_MODEL = "gpt-4o-mini"
ORACLE_MODEL = "gpt-4o-mini"
MAX_TURNS = 16
MAX_TEST_ROUNDS = 2
WORKERS = 2
_CLIENT = OpenAI(max_retries=6, timeout=90.0)
_lock = threading.Lock()

ROOT = Path(".").resolve()
CKPT = ROOT / "demo_rami_testloop.jsonl"
OUT_TXT = ROOT / "demo_rami_testloop_results.txt"

# the 10 pathologies that failed history-only (top-k run)
TARGET = [
    "Bronchiolitis", "Chagas", "Croup", "HIV (initial infection)", "Influenza",
    "PSVT", "Pancreatic neoplasm", "Panic attack", "Sarcoidosis",
    "Spontaneous rib fracture",
]

# ── scoring: synonyms for the 10 labels (lowercase); short/abbrev matched on word boundary ──
SYN: dict[str, list[str]] = {
    "Bronchiolitis": ["bronchiolitis"],
    "Chagas": ["chagas", "trypanosoma", "american trypanosomiasis"],
    "Croup": ["croup", "laryngotracheitis", "laryngotracheobronchitis"],
    "HIV (initial infection)": ["hiv", "acute retroviral", "seroconversion", "acute hiv"],
    "Influenza": ["influenza", "flu"],
    "PSVT": ["psvt", "paroxysmal supraventricular", "supraventricular tachycardia", "svt"],
    "Pancreatic neoplasm": ["pancreatic", "pancreas cancer", "pancreas tumor"],
    "Panic attack": ["panic attack", "panic disorder", "anxiety attack", "panic"],
    "Sarcoidosis": ["sarcoidosis"],
    "Spontaneous rib fracture": ["rib fracture", "fractured rib", "fracture of rib", "rib fractures"],
}
SHORT = {"tb", "flu", "svt", "sle", "hiv", "psvt", "panic"}


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", " ", (s or "").lower())


def name_matches(expected_label: str, predicted_name: str) -> bool:
    if not predicted_name:
        return False
    p = norm(predicted_name)
    for kw in SYN.get(expected_label, [norm(expected_label)]):
        kw = kw.strip()
        if kw in SHORT or len(kw) <= 4:
            if re.search(rf"\b{re.escape(kw)}\b", p):
                return True
        elif kw in p:
            return True
    return False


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
            model=PATIENT_MODEL, messages=msgs, temperature=0.3, max_tokens=120)
        reply = (r.choices[0].message.content or "").strip() or "I'm not sure."
        self._history.append({"role": "user", "content": doctor_line})
        self._history.append({"role": "assistant", "content": reply})
        return reply


# ── test-result oracle (knows the true disease) ───────────────────────────────
ORACLE_SYSTEM = """\
You are a clinical test-result generator for a medical simulation. The patient TRULY
has this condition: {disease}.
Their history (symptoms already told to the doctor): {case}

When the doctor orders specific tests or investigations, output the results the patient
would actually receive, phrased in FIRST PERSON as the patient reporting them back to the
doctor (e.g. "I did the chest X-ray. The report says ...").

Rules:
- Results MUST be realistic and consistent with the true condition AND the history.
- Report ONLY what the ordered tests would show. If an ordered test is not relevant or
  not discriminating for this condition, report it as normal / unremarkable.
- Do NOT state the overall diagnosis and do NOT say "you have X" — report findings only
  (values, imaging descriptions, positive/negative markers) and let the doctor interpret.
  You MAY name the specific test or marker even if it resembles the condition name
  (e.g. a serology or PCR test), but never announce the diagnosis conclusion.
- Keep it to 1-4 short sentences. No advice.
"""


class TestOracle:
    def __init__(self, client: OpenAI, pathology: str, case: str) -> None:
        self._client = client
        self._sys = ORACLE_SYSTEM.format(disease=pathology, case=case.strip())

    def results_for(self, tests: list[str]) -> str:
        user = ("The doctor ordered these tests / investigations: "
                + "; ".join(tests)
                + ". Report the results the patient receives, in first person, realistically, "
                  "without announcing any diagnosis.")
        r = self._client.chat.completions.create(
            model=ORACLE_MODEL,
            messages=[{"role": "system", "content": self._sys},
                      {"role": "user", "content": user}],
            temperature=0.2, max_tokens=220)
        return (r.choices[0].message.content or "").strip() or "The results are unremarkable."


# ── clinical-mode seed: run the full history→tests→final-diagnosis loop ────────
CLINICAL_SEED = (
    "[TEST HARNESS] The patient has already been greeted, identified and registered, and "
    "the conversation language is English. Do NOT greet or ask about language, name, age or "
    "registration again. Start immediately by asking the chief complaint, then take a focused "
    "history ONE question at a time and keep calling update_differential with your ranked "
    "candidates. UNLIKE a normal chat, in THIS evaluation the patient CAN and WILL undergo "
    "tests: once history narrows things down, call request_tests with the specific "
    "lab/imaging investigations that discriminate between your top candidates — the patient "
    "will come back with the results. Interpret the reported results, update your differential, "
    "and as soon as you are confident commit to a SINGLE most-likely FINAL diagnosis by calling "
    "save_visit(final_diagnosis=...). Do not drag it out: two rounds of tests at most."
)

FORCE_DECIDE = (
    "[TEST HARNESS] You now have enough test information. In your next reply commit to your "
    "single most likely FINAL diagnosis and call save_visit(final_diagnosis=...). Do not order "
    "more tests."
)


def _final_dx(brain: DrRami) -> str | None:
    """Pull final_diagnosis from the last save_visit tool call (brain doesn't store it)."""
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
    oracle_log: list[dict] = []
    try:
        doctor_line = brain._run()
        while turns < MAX_TURNS and not brain.ended:
            current = set(brain.tests_requested)
            new_tests = current - prev_tests
            if new_tests:
                # first time tests are ordered → snapshot history-only ranking
                if before_top1 is None:
                    before_top1 = _top1(brain)
                test_rounds += 1
                results = oracle.results_for(sorted(new_tests))
                oracle_log.append({"tests": sorted(new_tests), "results": results})
                prev_tests = current
                patient_line = results
                if test_rounds >= MAX_TEST_ROUNDS:
                    brain._messages.append({"role": "system", "content": FORCE_DECIDE})
            else:
                patient_line = patient.respond(doctor_line)
            doctor_line = brain.user_says(patient_line)
            turns += 1
    except Exception as exc:  # noqa: BLE001
        return {"id": vig.id, "expected": vig.expected_condition, "error": repr(exc),
                "before": None, "after": None, "before_ok": False, "after_ok": False,
                "turns": turns, "test_rounds": test_rounds, "tests": sorted(prev_tests),
                "oracle": oracle_log}

    after = _final_dx(brain) or _top1(brain)
    if before_top1 is None:            # doctor never ordered tests
        before_top1 = _top1(brain)
    final_top3 = [(d.get("name", "?"), round(float(d.get("probability_percent", 0))))
                  for d in (brain.differential or [])[:3]]
    return {
        "id": vig.id, "expected": vig.expected_condition,
        "before": before_top1, "after": after,
        "before_ok": name_matches(vig.expected_condition, before_top1),
        "after_ok": name_matches(vig.expected_condition, after),
        "turns": turns, "test_rounds": test_rounds,
        "tests": sorted(prev_tests), "final_top3": final_top3, "oracle": oracle_log,
    }


# ── checkpointing + robust two-phase run (reuses eval_topk pattern) ───────────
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
    demo_db.init_db()   # temp DB
    print(f"demo DB (isolated): {cfg.DB_PATH}")
    vigs = load_ddxplus("ddxplus", per_pathology=1, seed=0, non_emergent_only=True)
    by_cond = {v.expected_condition: v for v in vigs}
    cases = [by_cond[c] for c in TARGET if c in by_cond]
    missing_labels = [c for c in TARGET if c not in by_cond]
    if missing_labels:
        print("WARNING: not found in DDXPlus:", missing_labels)
    print(f"{len(cases)} cases | doctor={DOCTOR_MODEL} patient={PATIENT_MODEL} "
          f"oracle={ORACLE_MODEL} | test-loop\n", flush=True)

    done = load_ckpt()
    todo = [v for v in cases if v.expected_condition not in done]

    # phase 1: parallel
    if todo:
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            futs = {}
            for v in todo:
                futs[ex.submit(run_case, v)] = v
                time.sleep(1.0)
            for fut in as_completed(futs):
                r = fut.result()
                append_ckpt(r)
                if not r.get("error"):
                    done[r["expected"]] = r
                with _lock:
                    if r.get("error"):
                        print(f"  ER  {r['expected'][:26]:<26} {r['error'][:40]}", flush=True)
                    else:
                        print(f"  {_flag(r['before_ok'])}->{_flag(r['after_ok'])}  "
                              f"{r['expected'][:26]:<26} {str(r['before'])[:22]:<22} -> "
                              f"{str(r['after'])[:26]}", flush=True)

    # phase 2: sequential retry
    missing = [v for v in cases if v.expected_condition not in done]
    if missing:
        print(f"\nphase 2: sequential retry of {len(missing)} case(s) ...", flush=True)
        for v in missing:
            r = {"error": "init"}
            for attempt in range(5):
                r = run_case(v)
                if not r.get("error"):
                    break
                print(f"   retry {v.expected_condition} (#{attempt+1}) ...", flush=True)
                time.sleep(25 * (attempt + 1))
            append_ckpt(r)
            done[v.expected_condition] = r
            print(f"   done {v.expected_condition[:26]:<26} "
                  f"{_flag(r.get('before_ok'))}->{_flag(r.get('after_ok'))}", flush=True)

    # ── report ──
    results = [done[v.expected_condition] for v in cases]
    n = len(results)
    b = sum(r.get("before_ok", False) for r in results)
    a = sum(r.get("after_ok", False) for r in results)
    errs = sum(1 for r in results if r.get("error"))

    L = []
    L.append("=" * 82)
    L.append("  Dr. Rami DEMO — test-loop diagnostic accuracy (DEMO ONLY, not thesis numbers)")
    L.append("  history -> Rami orders tests -> oracle reports results -> final diagnosis")
    L.append(f"  doctor={DOCTOR_MODEL}  patient={PATIENT_MODEL}  oracle={ORACLE_MODEL}")
    L.append("  10 pathologies that FAILED history-only (top-k run)")
    L.append("-" * 82)
    L.append(f"  before (history only)  top-1 = {b}/{n}  ({b/n:.0%})")
    L.append(f"  after  (with tests)    top-1 = {a}/{n}  ({a/n:.0%})   rescued = {a - b}")
    L.append(f"  errors={errs}")
    L.append("=" * 82)
    L.append("")
    L.append(f"{'expected':<26}{'b>a':>5}  {'before(history)':<22} {'after(tests)':<24} tests")
    L.append("-" * 82)
    for r in results:
        if r.get("error"):
            L.append(f"{r['expected'][:25]:<26}{'ER':>5}  {r['error'][:60]}")
            continue
        ba = f"{_flag(r['before_ok'])}>{_flag(r['after_ok'])}"
        tests = ", ".join(r.get("tests", []))[:34]
        L.append(f"{r['expected'][:25]:<26}{ba:>5}  {str(r['before'])[:21]:<22} "
                 f"{str(r['after'])[:23]:<24} {tests}")
    report = "\n".join(L)
    print("\n" + report)
    OUT_TXT.write_text(report + "\n", encoding="utf-8")
    print(f"\nSaved: {OUT_TXT.name} , {CKPT.name}", flush=True)


if __name__ == "__main__":
    main()
