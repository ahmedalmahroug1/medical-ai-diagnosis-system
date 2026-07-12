# -*- coding: utf-8 -*-
"""
demo_rami_eval_think_mini.py
----------------------------
Conversational (interview) diagnosis with a HIDDEN persistent reasoning channel +
an explicit "widen the differential" instruction — the improvement Ahmed asked for.

Each turn the doctor returns JSON:
    { "thinking": <private notes, kept in the record and re-read every turn, NEVER
                   shown to the patient — the intent behind each question>,
      "differential": [<wide ranked list, up to 10>],
      "question": <the single spoken question the patient hears>,
      "ready": <bool> }
The private `thinking` is accumulated into the doctor's own context every turn (so
later questions understand what earlier ones were probing), but only `question` is
sent to the blind patient simulator. A final consolidation pass reads the full
transcript INCLUDING the private notes and emits the final ranked differential.

Same 36-case DDXPlus non-emergent subset, same blind patient simulator, same matcher,
gpt-4o-mini for doctor+patient, temp=0, up to 8 questions — so it is directly
comparable to:
    demo Rami (persona+tools):        33 / 56 / 58 / 58
    bare LLM interview (no thinking): 42 / 61 / 67 / 75

DEMO / experiment — not thesis numbers.

    set OPENAI_API_KEY=...
    python demo_rami_eval_think_mini.py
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
CKPT = ROOT / "demo_rami_think_mini.jsonl"
OUT_TXT = ROOT / "demo_rami_think_mini_results.txt"

# ── doctor with hidden persistent reasoning + wide differential ────────────────
THINK_DOCTOR_SYS = (
    "You are an expert physician conducting a focused diagnostic interview with a patient. "
    "You reason PRIVATELY before every question. Your private reasoning is kept in the record "
    "and you re-read it each turn, but it is NEVER shown to the patient — only your spoken "
    "question reaches them. Use it to remember what you suspect and what each question is meant "
    "to establish, so later questions build on earlier ones.\n"
    "Maintain a WIDE ranked differential: list as many plausible conditions as the evidence "
    "reasonably supports, aiming for 8-10 candidates, and DELIBERATELY include less-common or "
    "'do-not-miss' conditions that still fit the picture — do NOT collapse to only the two or "
    "three obvious ones. Re-rank it as answers come in.\n"
    "Ask ONE clear question at a time, in plain language, chosen to discriminate between your "
    "top candidates. Each turn return ONLY JSON with these keys:\n"
    '  "thinking": private notes — what you now suspect and why, what earlier answers '
    "established, and what the NEXT question is meant to confirm or rule out;\n"
    '  "differential": your current ranked list, most likely first, up to 10 specific '
    "condition names (not categories);\n"
    '  "question": the single next question to ask the patient;\n'
    '  "ready": true only when more questions would not change your ranking (or you have '
    f"asked about {MAX_INTERVIEW} questions), else false."
)

FINAL_SYS = (
    "You are an expert physician. Using the full interview transcript INCLUDING your own private "
    "notes, give your FINAL ranked differential diagnosis: most likely first, up to 10 specific "
    "condition names (not categories), widened to include plausible 'do-not-miss' conditions "
    'that still fit. Return ONLY JSON: {"differential": ["...", "..."]}.'
)

# ── blind history patient simulator — IDENTICAL to the other two eval scripts ──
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


def _parse_json(raw: str) -> dict:
    raw = (raw or "").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.S)
        return json.loads(m.group(0)) if m else {}


def _doctor_turn(messages: list[dict]) -> dict:
    r = _CLIENT.chat.completions.create(
        model=DOCTOR_MODEL, temperature=0.0, max_tokens=550,
        response_format={"type": "json_object"}, messages=messages)
    return _parse_json(r.choices[0].message.content or "")


def _doctor_final(transcript: str) -> list[str]:
    r = _CLIENT.chat.completions.create(
        model=DOCTOR_MODEL, temperature=0.0, max_tokens=320,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": FINAL_SYS},
                  {"role": "user", "content": transcript
                   + "\nGive your FINAL ranked differential as JSON."}])
    data = _parse_json(r.choices[0].message.content or "")
    diff = data.get("differential") or data.get("diagnoses") or []
    return [str(d).strip() for d in diff if str(d).strip()][:10]


def _dedup(names: list[str]) -> list[str]:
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

    # The doctor's own running context. The assistant's JSON (incl. private thinking) is
    # appended every turn, so on the next turn the model literally re-reads its own notes.
    messages: list[dict] = [
        {"role": "system", "content": THINK_DOCTOR_SYS},
        {"role": "user", "content":
            "A patient has arrived for a consultation. Begin the interview: reason privately, "
            "form your initial WIDE differential, and ask your first question. Return the JSON."},
    ]
    transcript = ""   # human-readable, for the final consolidation pass
    last_diff: list[str] = []
    turns = 0
    try:
        for turn in range(MAX_INTERVIEW):
            data = _doctor_turn(messages)
            thinking = str(data.get("thinking") or "").strip()
            diff = [str(d).strip() for d in (data.get("differential") or []) if str(d).strip()]
            question = str(data.get("question") or "").strip()
            ready = bool(data.get("ready"))
            if diff:
                last_diff = diff
            # persist the doctor's full turn (thinking + differential + question) into its context
            messages.append({"role": "assistant", "content": json.dumps(data, ensure_ascii=False)})
            transcript += (f"[doctor private notes] {thinking}\n"
                           f"[doctor differential] {', '.join(diff)}\n")
            if ready or not question:
                break
            ans = patient.respond(question)
            turns += 1
            transcript += f"Doctor: {question}\nPatient: {ans}\n"
            # feed the patient's answer back into the doctor's context for the next turn
            messages.append({"role": "user", "content": f"Patient: {ans}\n"
                             "Update your private notes and WIDE differential, then ask the next "
                             "question (or set ready=true). Return the JSON."})
        final = _dedup(_doctor_final(transcript) or last_diff)
        if not final:
            final = _dedup(last_diff)
    except Exception as exc:  # noqa: BLE001
        return {"id": vig.id, "expected": vig.expected_condition, "error": repr(exc),
                "turns": turns, "rank": 0, "ranked": []}

    expected, acceptable = expected_and_acceptable(vig.expected_condition)
    rank = _topk_rank(final, expected, acceptable)
    return {"id": vig.id, "expected": vig.expected_condition,
            "turns": turns, "rank": rank, "ranked": final[:10]}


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
    print(f"{len(vigs)} cases | doctor={DOCTOR_MODEL} patient={PATIENT_MODEL} temp=0 "
          f"max_q={MAX_INTERVIEW} | HIDDEN thinking + WIDE differential\n", flush=True)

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
    L.append("  gpt-4o-mini interview + HIDDEN persistent thinking + WIDE differential (36-case)")
    L.append(f"  doctor={DOCTOR_MODEL}  patient={PATIENT_MODEL}  temp=0  max_q={MAX_INTERVIEW}")
    L.append("  one case per DDXPlus non-emergent pathology — same cases as Rami / bare runs")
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
