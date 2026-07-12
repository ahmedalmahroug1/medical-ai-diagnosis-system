# -*- coding: utf-8 -*-
"""
demo_rami_eval_think2_mini.py
-----------------------------
Refined hidden-reasoning interview (Ahmed's revised idea, 2026-07-10):

  * DO NOT force the list wide. The doctor keeps a working TABLE of every condition
    it GENUINELY suspects — as broad as honest suspicion warrants, no padding, no
    dropping a real possibility — and DEVELOPS it with every answer (add / remove /
    re-rank by genuine likelihood).
  * The private "deep thinking" each turn focuses on (a) HOW TO SHARPEN the
    diagnosis (what is still uncertain and what info would cut it most) and
    (b) the DISCRIMINATING DIFFERENCES between the top suspects (what finding
    separates A from B). It is kept in the record and re-read each turn, never shown
    to the patient — only the spoken question reaches them.
  * The FINAL ranking is built from the DEVELOPED TABLE (names + for/against), NOT
    from the free-form thinking narrative — so we get the benefit of the
    discriminative reasoning without re-injecting the anchoring that hurt think-v1.

Same 36-case DDXPlus non-emergent subset, same blind patient simulator, same matcher,
gpt-4o-mini for doctor+patient, temp=0, up to 8 questions. Comparable to:
    demo Rami (persona+tools):                 33 / 56 / 58 / 58
    bare LLM interview:                        42 / 61 / 67 / 75
    think-v1 (forced-wide + persisted CoT):    31 / 53 / 61 / 64

DEMO / experiment — not thesis numbers.

    set OPENAI_API_KEY=...
    python demo_rami_eval_think2_mini.py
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
CKPT = ROOT / "demo_rami_think2_mini.jsonl"
OUT_TXT = ROOT / "demo_rami_think2_mini_results.txt"

# ── doctor: honest broad working table + discriminative deep thinking ──────────
THINK_DOCTOR_SYS = (
    "You are an expert physician conducting a focused diagnostic interview with a patient. "
    "Before every question you reason PRIVATELY. Your private reasoning is kept in the record "
    "and you re-read it each turn, but the patient NEVER sees it — only your spoken question "
    "reaches them.\n\n"
    "Keep a working TABLE of every condition you GENUINELY suspect. Make it as broad as your "
    "honest suspicion warrants — but do NOT pad it with conditions you do not actually suspect, "
    "and do NOT drop a real possibility just to keep it short. DEVELOP this table with EVERY "
    "answer: add conditions the new information raises, remove ones it excludes, and re-rank by "
    "genuine likelihood (most likely first).\n\n"
    "Your private THINKING each turn must focus on:\n"
    "  1. HOW TO SHARPEN the diagnosis — what is still uncertain, and which single piece of "
    "information would most reduce that uncertainty;\n"
    "  2. the DISCRIMINATING DIFFERENCES between your top suspects — for each close pair, the "
    "symptom / sign / test result that would separate them (what you'd expect in one but not "
    "the other).\n"
    "Then ask the ONE next question that best discriminates between your leading suspects.\n\n"
    "Return ONLY JSON each turn:\n"
    "{\n"
    '  "thinking": "<private: how to sharpen the dx + the key differences separating your top '
    'suspects>",\n'
    '  "suspects": [ {"name":"specific condition (not a category)", "for":"what fits", '
    '"against":"what argues against", "discriminator":"finding/test/answer that confirms or '
    'excludes it"}, ... ranked most-likely first ],\n'
    '  "question": "<the single next question the patient hears>",\n'
    '  "ready": <true only when more questions would not change your ranking, or after about '
    f"{MAX_INTERVIEW} questions; else false>\n"
    "}"
)

FINAL_SYS = (
    "You are an expert physician. You are given your working table of suspected conditions "
    "(each with what argues for and against it) and the interview transcript. Give your FINAL "
    "ranked differential diagnosis: most likely first, listing EVERY condition you still "
    "genuinely suspect — do NOT pad with conditions you do not suspect, and do NOT drop a real "
    "possibility. Up to 10 specific condition names (not categories). "
    'Return ONLY JSON: {"differential": ["...", "..."]}.'
)

# ── blind history patient simulator — IDENTICAL to the other eval scripts ──────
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


def _suspect_names(suspects) -> list[str]:
    out = []
    for s in suspects or []:
        if isinstance(s, dict):
            name = str(s.get("name") or "").strip()
        else:
            name = str(s).strip()
        if name:
            out.append(name)
    return out


def _suspects_table_text(suspects) -> str:
    lines = []
    for s in suspects or []:
        if isinstance(s, dict):
            lines.append(f"- {s.get('name','?')}: for={s.get('for','')}; "
                         f"against={s.get('against','')}")
        else:
            lines.append(f"- {s}")
    return "\n".join(lines) if lines else "(none)"


def _doctor_turn(messages: list[dict]) -> dict:
    r = _CLIENT.chat.completions.create(
        model=DOCTOR_MODEL, temperature=0.0, max_tokens=700,
        response_format={"type": "json_object"}, messages=messages)
    return _parse_json(r.choices[0].message.content or "")


def _doctor_final(qa_transcript: str, table_text: str) -> list[str]:
    user = (f"Interview transcript:\n{qa_transcript}\n\n"
            f"Your working table of suspects:\n{table_text}\n\n"
            "Give your FINAL ranked differential as JSON.")
    r = _CLIENT.chat.completions.create(
        model=DOCTOR_MODEL, temperature=0.0, max_tokens=320,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": FINAL_SYS},
                  {"role": "user", "content": user}])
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

    messages: list[dict] = [
        {"role": "system", "content": THINK_DOCTOR_SYS},
        {"role": "user", "content":
            "A patient has arrived for a consultation. Begin: reason privately (how to sharpen "
            "the diagnosis + the differences between your suspects), build your honest working "
            "table of suspected conditions, and ask your first question. Return the JSON."},
    ]
    qa_transcript = ""
    last_suspects = []
    turns = 0
    try:
        for turn in range(MAX_INTERVIEW):
            data = _doctor_turn(messages)
            suspects = data.get("suspects") or []
            question = str(data.get("question") or "").strip()
            ready = bool(data.get("ready"))
            if suspects:
                last_suspects = suspects
            # persist the doctor's full turn (thinking + table + question) into its context
            messages.append({"role": "assistant", "content": json.dumps(data, ensure_ascii=False)})
            if ready or not question:
                break
            ans = patient.respond(question)
            turns += 1
            qa_transcript += f"Doctor: {question}\nPatient: {ans}\n"
            messages.append({"role": "user", "content": f"Patient: {ans}\n"
                             "Develop your working table (add/remove/re-rank by genuine "
                             "likelihood), update your private thinking (how to sharpen the dx + "
                             "the differences separating your top suspects), then ask the next "
                             "question (or set ready=true). Return the JSON."})
        final = _dedup(_doctor_final(qa_transcript, _suspects_table_text(last_suspects)))
        if not final:
            final = _dedup(_suspect_names(last_suspects))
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
          f"max_q={MAX_INTERVIEW} | honest broad table + discriminative deep thinking\n",
          flush=True)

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
    L.append("  gpt-4o-mini interview + honest BROAD table + DISCRIMINATIVE deep thinking (36-case)")
    L.append(f"  doctor={DOCTOR_MODEL}  patient={PATIENT_MODEL}  temp=0  max_q={MAX_INTERVIEW}")
    L.append("  one case per DDXPlus non-emergent pathology — same cases as Rami / bare / think-v1")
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
