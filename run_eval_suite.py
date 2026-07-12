"""
run_eval_suite.py
-----------------
The ONE honest, provider-agnostic evaluation runner for the recovery work. It runs
the three thesis configurations over the SAME DDXPlus cases with the SAME fixed
patient simulator, so the deltas are attributable to the system, not the model:

    raw     — Raw LLM interview (no system): a doctor LLM interviews the patient
              simulator and returns a ranked differential. The honest baseline.
    sys     — System interview, non-destructive milestone, NO retrieval.
    fusion  — System interview, non-destructive milestone, + KB reciprocal-rank
              fusion (the retrieval that helps coverage).

Ablations (optional, via EVAL_CONFIGS): `override` (let evidence re-pick the lead),
`pubmed` (literature RAG on), `direct`/`direct_fusion` (open-book, to quantify the
interview-extraction gap).

Provider & model come from the environment, so the SAME script runs on Groq (free,
fast) or local Ollama (zero-cost) with no code change:

    # Groq (recommended headline):
    set LLM_PROVIDER=groq
    set GROQ_API_KEY=...
    set MODEL_REASONING=llama-3.3-70b-versatile
    set MODEL_FAST=llama-3.1-8b-instant
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python run_eval_suite.py

    # Local Ollama (zero cost, offline; slower):
    set LLM_PROVIDER=ollama
    set MODEL_REASONING=qwen3:14b
    set MODEL_FAST=qwen3:8b
    set MILESTONE_NODE_TIMEOUT_S=120
    set LLM_TIMEOUT_S=180
    python run_eval_suite.py

Knobs: EVAL_CONFIGS (comma list, default "raw,sys,fusion"), DDXPLUS_PER_PATHOLOGY
(default 3 → 108 cases; use 1 for a ~30-case smoke test), DDXPLUS_DIR (default
"ddxplus"), PATIENT_MODEL (default = MODEL_FAST), EVAL_MAX_INTERVIEW (default 12).

Resume-safe: each config writes results_<config>.jsonl and RE-RUNS any case that
errored or produced no candidates (rate-limit failures, throttled dead-ends), so an
interrupted run is completed by re-running until the summary shows no "unfinished".

⚠️ ENSEMBLE / `max` configs (ensemble_k>1) on a RATE-LIMITED FREE TIER will grind:
each case fires K× the differential calls, and a throttled provider makes every call
burn its full Retry-After budget, so one case can take hours. Run ensemble configs on
LOCAL OLLAMA (LLM_PROVIDER=ollama — no rate limit, zero cost; the intended path) or a
paid tier. If you must use a free API, keep ENSEMBLE_K small (2-3) AND set a low
LLM_MAX_RETRIES (e.g. 2) so a dead provider fails fast instead of grinding — the floor
then falls the case back to its differential rather than losing hours per case.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, ".")
os.environ.setdefault("ENABLE_SAFETY_GUARD", "false")

from app.evaluation.benchmarks import load_ddxplus, expected_and_acceptable
from app.evaluation.compare import EvalConfig, _build_service
from app.evaluation.metrics import condition_matches
from app.evaluation.patient import LLMPatientSimulator, llm_patient_factory
from app.evaluation.harness import EvaluationHarness
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from app.llm.split_gateway import SplitTierGateway
from app.persistence.database import Database
from app.persistence.store import ConsultationStore

KS = (1, 3, 5, 10)
DDXPLUS_DIR = os.environ.get("DDXPLUS_DIR", "ddxplus")
PER_PATHOLOGY = int(os.environ.get("DDXPLUS_PER_PATHOLOGY", "3"))
MAX_INTERVIEW = int(os.environ.get("EVAL_MAX_INTERVIEW", "12"))
ENSEMBLE_K = int(os.environ.get("ENSEMBLE_K", "5"))   # self-consistency samples for ensemble configs
ENSEMBLE_DELAY = float(os.environ.get("ENSEMBLE_CALL_DELAY_S", "0"))  # pacing between samples (free-tier 429s)
MODEL_R = os.environ.get("MODEL_REASONING", "gpt-4o-mini")
MODEL_F = os.environ.get("MODEL_FAST", MODEL_R)
PATIENT_MODEL = os.environ.get("PATIENT_MODEL", MODEL_F)
# Namespace results by model so several models can be compared without file collisions:
# results_<tag>_<config>.jsonl. Default tag derived from the reasoning model name.
RESULTS_TAG = os.environ.get("RESULTS_TAG", MODEL_R).replace("/", "-").replace(":", "-").replace(".", "")


# ── scoring ───────────────────────────────────────────────────────────────────

def topk_hit(candidates, expected, acceptable, k) -> int:
    for i, cand in enumerate(candidates[:k], 1):
        if condition_matches(cand, expected, acceptable):
            return i
    return 0


def _ranked_from_hypotheses(hyps) -> list[str]:
    """Rank a bare list of Hypothesis by confidence into de-duplicated condition
    names. This is the FLOOR: the differential the milestone actually produced,
    recoverable even when the downstream working-diagnosis node timed out or failed."""
    ranked: list[str] = []
    for h in sorted(hyps or [], key=lambda h: h.confidence, reverse=True):
        name = (h.condition or "").strip()
        if name and not any(condition_matches(name, e) for e in ranked):
            ranked.append(name)
    return ranked


def _ranked_system(working) -> list[str]:
    if working is None:
        return []
    ranked: list[str] = []
    primary = (working.condition or "").strip()
    if primary:
        ranked.append(primary)
    for h in sorted(working.differential, key=lambda h: h.confidence, reverse=True):
        name = (h.condition or "").strip()
        if name and not any(condition_matches(name, e) for e in ranked):
            ranked.append(name)
    return ranked


# ── raw LLM interview (no system) ───────────────────────────────────────────────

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


async def _raw_interview_one(doctor_gw, patient_gw, v) -> list[str]:
    # FAIRNESS: the raw baseline's doctor uses the SAME reasoning model the system uses,
    # so the comparison isolates the ARCHITECTURE, not the model. The patient runs on the
    # fixed patient gateway (shared with every config), never the doctor's model.
    patient = LLMPatientSimulator(patient_gw, v, model=ModelTier.FAST)
    transcript = "Patient: I haven't been feeling well and wanted to get checked.\n"
    for turn in range(MAX_INTERVIEW):
        q = (await doctor_gw.complete_text(
            system=_DOCTOR_SYS,
            user=transcript + "\nDoctor (your next question, or DIAGNOSE if ready):",
            model=ModelTier.REASONING,
        )).strip()
        if q.upper().startswith("DIAGNOSE"):
            break
        transcript += f"Doctor: {q}\n"
        ans = await patient.respond(question=q, turn_index=turn)
        if not ans:
            break
        transcript += f"Patient: {ans}\n"
    data = await doctor_gw.complete_structured(
        system=_DIAGNOSE_SYS,
        user=transcript + "\nGive your ranked differential as JSON.",
        model=ModelTier.REASONING,
    )
    diff = data.get("differential") or data.get("diagnoses") or []
    return [str(d) for d in diff if str(d).strip()][:10]


# ── config table ────────────────────────────────────────────────────────────────

def _make_config(key: str) -> EvalConfig:
    # DIRECT (open-book) configs hand the whole case in one message, so the interview
    # must converge to the milestone immediately — max_interview_iterations=1. The
    # interview configs use the full cap.
    is_direct = key.startswith("direct")
    # LEAN by default: the accuracy eval only needs differential→fusion→working_dx
    # (identical top-k under non-destructive mode) — far fewer API tokens. Disable with
    # EVAL_LEAN=0 to run the full deployed pipeline (report/tests/med-safety/synthesis).
    lean = os.environ.get("EVAL_LEAN", "1") != "0"
    base = dict(name=key, reasoning_model=MODEL_R, fast_model=MODEL_F,
                max_interview_iterations=1 if is_direct else MAX_INTERVIEW,
                build_report=False, lean=lean, ensemble_delay_s=ENSEMBLE_DELAY)
    table = {
        "sys":              dict(),
        "fusion":           dict(use_kb_fusion=True),
        "override":         dict(use_kb_fusion=True, evidence_can_override=True),
        "pubmed":           dict(use_pubmed=True),
        "direct":           dict(),
        "direct_fusion":    dict(use_kb_fusion=True),
        # accuracy-over-speed levers (self-consistency ensemble ± KB fusion ± refute):
        "ensemble":         dict(ensemble_k=ENSEMBLE_K),
        "ensemble_fusion":  dict(ensemble_k=ENSEMBLE_K, use_kb_fusion=True),
        "refute":           dict(refute=True),
        # the full "max accuracy" config: ensemble + KB coverage + refutation.
        "max":              dict(ensemble_k=ENSEMBLE_K, use_kb_fusion=True, refute=True),
    }
    return EvalConfig(**base, **table[key])


def _full_symptom_message(v) -> str:
    """Open-book message: hand the diagnoser the whole case at once."""
    return (
        "Here is everything about my situation. "
        f"{v.case_description or v.chief_complaint} "
        "Please assess what is most likely."
    )


# ── driver ──────────────────────────────────────────────────────────────────────

def _load_done(out: Path) -> dict:
    done = {}
    if out.exists():
        for ln in out.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                try:
                    r = json.loads(ln); done[r["id"]] = r  # last line for an id wins
                except Exception:  # noqa: BLE001
                    pass
    return done


def _is_complete(row) -> bool:
    """A case counts as DONE for resume only if it produced candidates and had no
    error. Rows with an error or an empty candidate list (e.g. a rate-limit failure
    or a throttled dead-end) are re-run on the next invocation instead of being
    frozen as a permanent 0 — the whole point of a resume-safe runner."""
    return bool(row) and not row.get("error") and bool(row.get("candidates"))


async def _run_config(key: str, vigs, sys_gw, patient_gw) -> Path:
    out = Path(f"results_{RESULTS_TAG}_{key}.jsonl")
    done = _load_done(out)
    n_complete = sum(1 for r in done.values() if _is_complete(r))
    todo = [v for v in vigs if not _is_complete(done.get(v.id))]
    print(f"\n=== config '{key}' — {n_complete}/{len(vigs)} done, {len(todo)} to run ===")
    is_direct = key.startswith("direct")
    is_raw = key == "raw"

    for i, v in enumerate(todo, 1):
        acc = expected_and_acceptable(v.expected_condition)[1]
        t0 = time.perf_counter()
        candidates: list[str] = []
        err = None
        try:
            if is_raw:
                candidates = await _raw_interview_one(sys_gw, patient_gw, v)
            else:
                db = Database(":memory:")
                await db.connect()
                try:
                    service = _build_service(db, _make_config(key), gateway=sys_gw)
                    store = ConsultationStore(db)
                    state = await service.start()
                    sid = state.session.session_id
                    harness = EvaluationHarness(
                        service, store,
                        responder_factory=llm_patient_factory(patient_gw),
                    )
                    await harness._apply_patient_context(sid, v)
                    if is_direct:
                        from app.core.enums import DiagnosticPhase
                        outcome = await service.send(session_id=sid, message=_full_symptom_message(v))
                        guard = 0
                        while outcome.phase is not DiagnosticPhase.COMPLETE and not outcome.escalated and guard < 3:
                            outcome = await service.send(session_id=sid, message="That's all I can tell you.")
                            guard += 1
                    else:
                        await harness._drive(sid, v, harness._responder_factory(v))
                    final = await store.load(sid)
                    working = final.visit.working_diagnosis if final else None
                    candidates = _ranked_system(working)
                    # FLOOR: if the working-diagnosis node timed out or failed, the
                    # milestone degrades to a "see a clinician" reply and leaves no
                    # working_diagnosis — but the differential node ran BEFORE it and
                    # its ranking is persisted on the visit. Fall back to that so a
                    # correct differential is never thrown away just because the final
                    # synthesis call was throttled. System is then >= its differential.
                    if not candidates and final is not None:
                        candidates = _ranked_from_hypotheses(final.visit.differential)
                finally:
                    await db.close()
        except Exception as e:  # noqa: BLE001
            err = str(e)[:200]
        lat = round(time.perf_counter() - t0, 1)
        # No candidates AND no exception means a silent dead-end (e.g. the differential
        # itself produced nothing): record it as an explicit error so the summary is
        # honest and the resume logic re-runs the case rather than scoring it 0/blank.
        if not candidates and err is None:
            err = "no candidates produced (empty differential / milestone dead-end)"

        row = {"id": v.id, "expected": v.expected_condition,
               "candidates": candidates[:10], "latency_s": lat}
        if err:
            row["error"] = err
        for k in KS:
            row[f"top{k}"] = topk_hit(candidates, v.expected_condition, acc, k) > 0
        with out.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

        mark = "OK" if row["top1"] else ("t5" if row["top5"] else ("t10" if row["top10"] else "X"))
        head = candidates[0] if candidates else (err or "?")
        print(f"  [{i:03d}/{len(todo)}] {mark:3s} {v.expected_condition:30s} -> {head}")

    return out


def _summ(out: Path, n_total: int) -> str:
    done = _load_done(out)
    scored = [r for r in done.values() if _is_complete(r)]
    n = len(scored)
    n_err = len(done) - n
    if not n:
        tail = f"  ({n_err} errored, retry to resume)" if n_err else " (no results)"
        return f"{out.stem:16s}{tail}"
    h = {k: sum(1 for r in scored if r.get(f"top{k}")) for k in KS}
    parts = " ".join(f"t{k}={h[k]*100//n}%" for k in KS)
    err_note = f"  [{n_err} unfinished — re-run to complete]" if n_err else ""
    return f"{out.stem:16s} N={n:3d}  {parts}{err_note}"


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")
    configs = [c.strip() for c in os.environ.get("EVAL_CONFIGS", "raw,sys,fusion").split(",") if c.strip()]

    vigs = load_ddxplus(DDXPLUS_DIR, per_pathology=PER_PATHOLOGY, seed=0, non_emergent_only=True)
    limit = int(os.environ.get("EVAL_LIMIT", "0"))
    if limit > 0:
        vigs = vigs[:limit]
    provider = os.environ.get("LLM_PROVIDER", "openai")

    # SPLIT MODE (EVAL_SPLIT=1): run the high-frequency FAST-tier traffic (patient
    # simulator, turn classifier, extraction) on a free LOCAL model and send only the
    # scarce REASONING calls to the API. This is what makes a free-tier daily quota
    # actually reach the end of a run — the auxiliary calls no longer burn it — and it
    # holds the patient/routing constant across every API model compared.
    if os.environ.get("EVAL_SPLIT", "0") != "0":
        fast_provider = os.environ.get("EVAL_FAST_PROVIDER", "ollama")
        fast_model = os.environ.get("EVAL_FAST_MODEL", "llama3.2:3b")
        fast_gw = make_gateway(provider=fast_provider,
                               models={ModelTier.FAST: fast_model, ModelTier.REASONING: fast_model})
        reasoning_gw = make_gateway(provider=provider,
                                    models={ModelTier.FAST: MODEL_R, ModelTier.REASONING: MODEL_R})
        sys_gw = SplitTierGateway(fast=fast_gw, reasoning=reasoning_gw)
        patient_gw = fast_gw  # patient runs on the free local model too
        print(f"SPLIT: reasoning={provider}/{MODEL_R}  fast+patient={fast_provider}/{fast_model}  tag={RESULTS_TAG}")
    else:
        sys_gw = make_gateway(models={ModelTier.FAST: MODEL_F, ModelTier.REASONING: MODEL_R})
        patient_gw = make_gateway(models={ModelTier.FAST: PATIENT_MODEL, ModelTier.REASONING: PATIENT_MODEL})
        print(f"Provider={provider}  reasoning={MODEL_R}  fast={MODEL_F}  patient={PATIENT_MODEL}  tag={RESULTS_TAG}")
    print(f"Cases={len(vigs)} (per_pathology={PER_PATHOLOGY})  configs={configs}  max_interview={MAX_INTERVIEW}")

    outs = []
    for key in configs:
        outs.append((key, await _run_config(key, vigs, sys_gw, patient_gw)))

    print("\n" + "=" * 60)
    print(f"HONEST EVAL SUMMARY — {provider} / {MODEL_R} — {len(vigs)} cases")
    print("=" * 60)
    for key, out in outs:
        print(_summ(out, len(vigs)))


if __name__ == "__main__":
    asyncio.run(main())
