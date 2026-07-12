# -*- coding: utf-8 -*-
"""
demo_rami_eval_topk_mini.py
---------------------------
History-only top-k diagnostic eval of the demo "Dr. Rami" brain, run on the SAME
36-case DDXPlus non-emergent subset (one case per pathology) used by the earlier
gpt-4o demo top-k run — but with the doctor model set to **gpt-4o-mini**.

Flow (history only, NO test loop):
  * a blind patient simulator answers Rami's history questions from case_description
    (it is structurally blind to the label — it never sees expected_condition),
  * Rami takes a focused history and keeps calling update_differential,
  * after the interview we read Rami's final ranked differential and score
    top-1 / top-3 / top-5 / top-10 with the project's own lenient matcher
    (app.evaluation.metrics.condition_matches + DDXPLUS_SYNONYMS).

Reproducibility: doctor + patient run at temperature 0.

DEMO ONLY — not thesis numbers.

    set OPENAI_API_KEY=...
    python demo_rami_eval_topk_mini.py
"""
from __future__ import annotations

import json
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
cfg.DB_PATH = Path(tempfile.mkdtemp(prefix="rami_topk_")) / "eval.db"
cfg.LLM_MODEL = "gpt-4o-mini"      # <<< the model under test
cfg.LLM_TEMPERATURE = 0.0         # reproducibility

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
MAX_TURNS = 8
WORKERS = 3
_CLIENT = OpenAI(max_retries=6, timeout=90.0)
_lock = threading.Lock()

ROOT = Path(".").resolve()
CKPT = ROOT / "demo_rami_topk_mini.jsonl"
OUT_TXT = ROOT / "demo_rami_topk_mini_results.txt"


# ── blind history patient simulator (identical contract to the test-loop eval) ──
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


# ── clinical-mode seed: history only, always keep a ranked differential ────────
CLINICAL_SEED = (
    "[TEST HARNESS] The patient has already been greeted, identified and registered, and "
    "the conversation language is English. Do NOT greet, and do NOT ask about language, "
    "name, age, sex or registration. Start immediately by asking the chief complaint, then "
    "take a focused history ONE question at a time. After every answer, call "
    "update_differential with your FULL ranked list of candidate diagnoses — include as many "
    "plausible candidates as you reasonably can (aim for up to 10), most to least likely. "
    "This is a HISTORY-ONLY evaluation: do NOT call request_tests, do NOT call save_visit, and "
    "do NOT call end_session — just keep interviewing and updating the differential."
)

FINALIZE = (
    "[TEST HARNESS] The interview is over. In your next reply, call update_differential ONE "
    "last time with your FINAL ranked list of up to 10 candidate diagnoses (most to least "
    "likely) based on everything the patient told you. Do not order tests."
)


def _ranked_names(brain: DrRami) -> list[str]:
    """Dr. Rami's differential names, ranked (the tool already sorts by probability)."""
    out: list[str] = []
    for d in (brain.differential or []):
        name = (d.get("name") or "").strip()
        if name and not any(condition_matches(name, e) for e in out):
            out.append(name)
    return out


def _topk_rank(names: list[str], expected: str, acceptable: tuple[str, ...]) -> int:
    """1-based rank of the first matching candidate, or 0 if not in the list."""
    for i, cand in enumerate(names, 1):
        if condition_matches(cand, expected, acceptable):
            return i
    return 0


def run_case(vig) -> dict:
    client = _CLIENT
    case = vig.case_description or f"You came to the doctor because: {vig.chief_complaint}"
    patient = PatientSim(client, case)

    brain = DrRami(client)
    brain.language = "en"
    brain._messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "system", "content": CLINICAL_SEED},
    ]

    turns = 0
    try:
        doctor_line = brain._run()
        while turns < MAX_TURNS and not brain.ended:
            patient_line = patient.respond(doctor_line)
            turns += 1
            if turns >= MAX_TURNS:
                brain._messages.append({"role": "system", "content": FINALIZE})
            doctor_line = brain.user_says(patient_line)
    except Exception as exc:  # noqa: BLE001
        return {"id": vig.id, "expected": vig.expected_condition, "error": repr(exc),
                "turns": turns, "rank": 0, "ranked": []}

    expected, acceptable = expected_and_acceptable(vig.expected_condition)
    names = _ranked_names(brain)
    rank = _topk_rank(names, expected, acceptable)
    return {
        "id": vig.id, "expected": vig.expected_condition,
        "turns": turns, "rank": rank, "ranked": names[:10],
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


def _hit(rank: int, k: int) -> bool:
    return 1 <= rank <= k


def main() -> None:
    demo_db.init_db()   # temp DB
    print(f"demo DB (isolated): {cfg.DB_PATH}")
    vigs = load_ddxplus("ddxplus", per_pathology=1, seed=0, non_emergent_only=True)
    print(f"{len(vigs)} cases | doctor={DOCTOR_MODEL} patient={PATIENT_MODEL} "
          f"temp=0 | history-only top-k\n", flush=True)

    done = load_ckpt()
    todo = [v for v in vigs if v.expected_condition not in done]

    # phase 1: parallel
    if todo:
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            futs = {}
            for v in todo:
                futs[ex.submit(run_case, v)] = v
                time.sleep(0.4)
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
                        tag = f"@{rk}" if rk else "miss"
                        print(f"  {tag:>5}  {r['expected'][:26]:<26} "
                              f"{(r['ranked'][0] if r['ranked'] else '-')[:34]}", flush=True)

    # phase 2: sequential retry of errors/missing
    missing = [v for v in vigs if v.expected_condition not in done]
    if missing:
        print(f"\nphase 2: sequential retry of {len(missing)} case(s) ...", flush=True)
        for v in missing:
            r = {"error": "init"}
            for attempt in range(4):
                r = run_case(v)
                if not r.get("error"):
                    break
                print(f"   retry {v.expected_condition} (#{attempt+1}) ...", flush=True)
                time.sleep(15 * (attempt + 1))
            append_ckpt(r)
            done[v.expected_condition] = r
            rk = r.get("rank", 0)
            print(f"   done {v.expected_condition[:26]:<26} {('@'+str(rk)) if rk else 'miss'}",
                  flush=True)

    # ── report ──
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
    L.append("  Dr. Rami DEMO — history-only top-k diagnostic accuracy (DEMO ONLY, not thesis)")
    L.append(f"  doctor={DOCTOR_MODEL}  patient={PATIENT_MODEL}  temp=0  max_turns={MAX_TURNS}")
    L.append("  one case per DDXPlus non-emergent pathology (36-case subset)")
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
        tag = f"@{rk}" if rk else "·"
        first = (r["ranked"][0] if r["ranked"] else "-")
        L.append(f"{r['expected'][:29]:<30}{tag:>5}   {first[:44]}")
    report = "\n".join(L)
    print("\n" + report)
    OUT_TXT.write_text(report + "\n", encoding="utf-8")
    print(f"\nSaved: {OUT_TXT.name} , {CKPT.name}", flush=True)


if __name__ == "__main__":
    main()
