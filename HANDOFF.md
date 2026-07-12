# PROJECT HANDOFF v2 — Medical AI Clinical Decision-Support System (V3 Backend)

> **Purpose.** Context-transfer document. Paste it (plus the code) at the start of
> a new conversation to continue the build without re-deriving anything. Read it
> top to bottom once before resuming. **This is v2 — it supersedes the original
> HANDOFF.md, which stopped at File 4 and is now stale.**

---

## 0. How to resume in a new conversation

Attach the whole `medical_ai/` tree (or the `medical_ai_project.zip` archive) AND
this file. Start the new chat with something like:

> "I'm continuing a graduation project — a medical AI clinical decision-support
> system. Attached is HANDOFF v2 and the full code (medical_ai/). Read the handoff
> first, then continue from §11 'Remaining work'. Keep the same rules: brutally
> honest, no flattery, complete working code one file at a time, test before moving
> on, warn about anything that breaks in the defense, no LangChain/CrewAI."

**Important about the environment:** the assistant's sandbox has NO network and no
pydantic/aiosqlite/httpx/fastapi/openai installed. It verifies what it can with
`py_compile` and stdlib-only logic runs; the developer (Ahmed) runs the full
suites in his own env and pastes results. This has worked well — keep it.

---

## 1. Developer & project

- **Developer:** Ahmed Mahroug — IT engineering student, Libya. Graduation project.
- **Working rules:** brutally honest, no flattery; complete working code, not
  pseudocode; one file at a time, wait for test results before moving on; warn
  about defense risks; no LangChain/CrewAI (built from scratch); Python + FastAPI;
  OpenAI GPT-4o; SQLite; simple HTML/CSS/JS frontend (not built yet).
- **Style that works:** every file explains WHY it exists, flags deviations from
  this handoff, and flags defense risks. Push back honestly; the developer catches
  real design issues — engage as genuine design review, not validation.

---

## 2. What the system is (unchanged, core framing)

A **clinical decision-support and triage assistant**, NOT a doctor replacement.
Two independent safety layers, both required:
1. **Doctor-approval gate** — every report is `draft → pending → approved/rejected`
   and has NO clinical authority until a licensed clinician approves it.
2. **Red-flag safety guard** — runs on EVERY patient turn, before the router, can
   escalate to emergency/urgent care, overrides everything.

Convergence model: the system converges to a **working diagnosis** gated by
confidence × harm-if-wrong. Low confidence or high harm → recommend a test / route
to in-person care. Never tells a patient to skip a clinician on a consequential
decision.

---

## 3. Architecture (settled — do not re-derive)

```
Clients (web / robot+voice)   ← thin; text is the single source of truth
      │
  API layer (FastAPI + SSE)               ← File 8b
      │
  SAFETY GUARD  ← red-flag every turn; can interrupt + escalate; above router  ← File 4
      │
  ConsultationService (orchestrator)      ← File 8: load → guard → route → save
      │
  INTAKE ROUTER ← dispatches a turn to ONE path; owns transitions  ← File 5
      │
  PATHS (peers): DIAGNOSIS (built) · treatment/qa/follow-up/test-review (later)
      │  DIAGNOSIS path  ← File 6 (cheap loop) + File 7b (milestone)
      │    cheap LOOP every turn (1 structured call → IntakeResult):
      │      understanding → hypotheses → sufficiency gate → next question
      │      gate: converge if (model.sufficient AND top-conf ≥ 0.5) OR iters ≥ 8
      │    on convergence → MILESTONE (run once, DAG via executor ← File 7):
      │      differential → {test_rec, med_safety, evidence:PubMed (parallel)}
      │      → ranking/verification → working_diagnosis (risk-gated) → report(PENDING)
      │
  SHARED STATE = BLACKBOARD, 3 tiers by LIFETIME  ← File 1
    PatientRecord (permanent) · VisitState (per visit) · SessionState (per chat)
      │
  Infra: LLM Gateway (File 3) · Persistence aiosqlite (File 2) · Evaluation (File 9)
```

**Coordination rule (thesis spine):** nothing calls anything. Components coordinate
by reading/writing the shared blackboard. One authority decides per level (router →
paths; loop controller → agents). This is the **blackboard model** (cite Hayes-Roth,
Hearsay-II) and is the answer to the "architectural complexity" gap in Chapter 2.

**Honest MAS framing:** the *paths + router + blackboard* are the multi-agent
system (real autonomy, indirect coordination). Individual stateless LLM-calling
functions are **capabilities/services**, not "agents" — don't oversell them.

---

## 4. RESOLVED design points (do not re-litigate)

- **Typed gateway (was §8 open):** `complete_typed(schema, ...) -> T` is now a
  CONCRETE method on the `LLMGateway` ABC in base.py (not abstract-per-impl).
  Single validation/error point; openai_gateway + FakeGateway need no override.
  base.py imports pydantic (BaseModel/ValidationError/TypeVar) as a result.
- **Path transitions (was §9 open):** vocabulary is EXACTLY THREE — `stay`,
  `switch(route)`, `suspend(route)`. Paths return a `PathResult(reply, transition)`;
  the Router performs the switch. `PathResult`/`Transition` are frozen dataclasses
  in the routing layer (control-flow, not persisted) — DEVIATION from original
  handoff which grouped them with state models; justified. Only `resume_route:
  Route | None` was added to `VisitState` (persisted). Round trips: a suspending
  path writes its own `resume_route`; the interim path reads the blackboard.
- **Gateway model override:** `OpenAIGateway(models={ModelTier.X: "name"})` overrides
  the tier→model map (so the eval can swap models per run without touching env).
- **Router caller contract:** the router applies transitions internally; the caller
  (ConsultationService) must NOT re-apply `result.transition`.

---

## 5. What is BUILT and TESTED — Files 1–9 + extras (the whole spine is DONE)

Project root `medical_ai/`, package `app/`. Tests are standalone runners:
`python -m tests.test_<name>` (no pytest). `pip install -r requirements.txt` first.

| # | Area | Files | Tests | Status |
|---|------|-------|-------|--------|
| 1 | State / blackboard | `app/core/enums.py`, `state.py` | test_state (11) | ✅ pass |
| 2 | Persistence (aiosqlite) | `app/persistence/database.py`, `repositories.py`, `store.py` | test_persistence (15) | ✅ pass |
| 3 | LLM gateway | `app/llm/base.py`, `openai_gateway.py`, `app/config/settings.py`, `tests/fakes.py` | test_llm (12) | ✅ pass |
| 4 | Safety guard | `app/safety/rules.py`, `guard.py` | test_rules (15) + test_guard (9) | ✅ pass |
| 5 | Router + Path contract | `app/routing/router.py`, `contract.py`, `classifier.py` | test_router (7) | ✅ pass |
| 6 | Diagnosis path (cheap loop) | `app/paths/diagnosis/path.py`, `schemas.py` | test_diagnosis (9) | ✅ pass |
| 7 | Parallel executor (DAG) | `app/execution/executor.py` | test_executor (13) | ✅ pass |
| 7b| Clinical milestone | `app/paths/diagnosis/milestone.py`, `retrieval.py` | test_milestone (6) | ⏳ dev-env |
| 8 | Orchestrator | `app/orchestration/service.py` | test_service (7) | ⏳ dev-env |
| 8b| FastAPI + SSE | `app/api/app.py`, `routes.py`, `schemas.py` | test_api (6) | ⏳ dev-env |
| 9 | Evaluation harness | `app/evaluation/metrics.py`, `vignettes.py`, `harness.py`, `run.py` | test_eval_metrics (8) ✅ + test_eval_harness (4) ⏳ | metrics pass |
| + | PubMed RAG retriever | `app/paths/diagnosis/pubmed.py` | test_pubmed (5) | ⏳ dev-env |
| + | Comparison harness | `app/evaluation/compare.py` | test_compare (2) | ⏳ dev-env |
| + | LLM patient simulator | `app/evaluation/patient.py` | test_patient (7) | ⏳ dev-env |

"⏳ dev-env" = code complete and py_compile-clean; tests need pydantic/aiosqlite/
httpx/fastapi, so **Ahmed must run them in his env and confirm green.** "✅ pass"
= already run green (in sandbox where stdlib-only, or by Ahmed).

Key behaviours to know:
- **FakeGateway** (`tests/fakes.py`) + keyword-dispatch fakes let every path be
  tested offline. The eval/patient tests dispatch canned responses by a keyword in
  each prompt (e.g. "triage screener", "interviewing component", "refining a
  differential", "produce a working diagnosis", …). If you change those prompt
  strings, update the test keywords.
- **Milestone DAG:** only `differential` is load-bearing; evidence sources are
  OPTIONAL deps of ranking (a failed PubMed call → ranking still runs). TWO
  deterministic safety floors: working-dx forces a confirmation_pathway when risk
  HIGH/CRITICAL or confidence < 0.6; the patient reply is composed deterministically
  (no hallucinated safety wording; always names clinician review). Report → PENDING_APPROVAL.
- **PubMedRetriever:** async NCBI E-utilities (esearch→efetch→parse XML). Only module
  importing `httpx`. Returns [] on no matches, raises `PubMedError` on failure
  (executor isolates it). NOT re-exported from the diagnosis `__init__` (import
  explicitly). Query = OR of top-3 condition names (basic — see risks).
- **Evaluation:** `metrics.py` is pure stdlib (Brier, ECE, reliability bins, latency)
  — offline-testable, trustworthy. `harness.py` drives the REAL ConsultationService
  per vignette. `compare.py` sweeps model × RAG configs → table (acc/ECE/Brier/lat).
  `patient.py` is the LLM patient simulator (below). `run.py`/`compare.py` are LIVE
  entrypoints (need OPENAI_API_KEY; cost scales with configs×vignettes×calls).
- **LLM patient simulator** (`patient.py`): answers the system's interview questions
  turn-by-turn from a hidden `case_description`, **blind to `expected_condition`** (it
  structurally cannot leak the label). Implements `PatientResponder`. Wired via the
  harness `responder_factory`. The patient model is held FIXED across configs in
  compare.py so the comparison isolates the system under test. NOT in the package
  `__init__` (keeps pure metrics importable without pydantic).

---

## 6. How to run the evaluations (the Results-chapter tool)

```bash
pip install -r requirements.txt
export OPENAI_API_KEY=...        NCBI_EMAIL=...       NCBI_API_KEY=...   # NCBI optional
export LLM_TEMPERATURE=0          # reproducibility — important
python -m app.evaluation.run      # single config, full report
python -m app.evaluation.compare  # model × RAG grid (edit DEFAULT_CONFIGS)
```
`compare.py`: `USE_LLM_PATIENT`/`PATIENT_MODEL` toggle the simulator; `DEFAULT_CONFIGS`
is the grid; swap `SAMPLE_VIGNETTES` for the real set. Reports N, conv, acc, ECE,
Brier, mean latency per config.

---

## 7. requirements.txt (current)

`pydantic>=2,<3`, `aiosqlite>=0.19`, `openai>=1.30`, `fastapi`, `uvicorn`,
`sse-starlette`, `httpx`.

settings.py env knobs: `OPENAI_API_KEY`, `MODEL_FAST` (gpt-4o-mini),
`MODEL_REASONING` (gpt-4o), `LLM_TIMEOUT_S`, `LLM_MAX_RETRIES`, `LLM_TEMPERATURE`,
`DB_PATH`, and NCBI: `NCBI_EUTILS_BASE`, `NCBI_API_KEY`, `NCBI_TOOL`, `NCBI_EMAIL`,
`PUBMED_TIMEOUT_S`, `PUBMED_MAX_RESULTS`.

---

## 8. Thesis documents

- **Chapter 1 (Introduction):** WRITTEN this session → `Chapter_1_Introduction.docx`.
  Title used: "A Unified Multi-Agent Architecture for Reliable Clinical Decision
  Support: Integrating Conversational Diagnosis, Retrieval-Augmented Reasoning, and
  Clinician Oversight." Sections 1.1–1.8. **Written honestly:** §1.5 frames
  translation/robot/voice/image/face-rec as future work, and the evaluation as
  vignette + simulated-patient (not clinical validity). **This CONTRADICTS Chapter 2
  Table 2.3 (multilingual ✓) — must be reconciled before submission.**
- **Chapter 2 (Theoretical Framework):** exists (`Untitled document (1).docx`).
  Outstanding fixes (defense risks): multilingual claimed as filled but build is
  English-only; Table 2.3 all-✓ (each ✓ is a demo a committee can demand); duplicate
  figure/table numbers (two "Figure 2.3", two "Table 2.1"); ZERO in-text citations
  for ~13 named systems; verify BioMedLM attribution. Logical spine is strong — keep it.

---

## 9. FLAGGED DEFENSE RISKS (open unless noted)

1. **[CRITICAL] Doctor-approval gate not operable via API.** Reports reach
   PENDING_APPROVAL but there is NO endpoint for a clinician to list/approve/reject.
   The thesis-central claim is not demonstrable. **Highest-priority next build.**
2. **[CRITICAL] Chapter 1 vs Chapter 2 multilingual contradiction** (see §8). Resolve.
3. **"Calibrated" claim** is now MEASURABLE (File 9) but UNBACKED until run live on a
   real vignette set. Either claim with ECE data or soften to "model-reported."
4. **Vignettes + case_descriptions are author-written, not clinician-reviewed** —
   biggest credibility gap in the evaluation. Need dozens, clinician-reviewed or a
   recognized benchmark. Small N → ECE/Brier meaningless; always report N.
5. **Simulated patient ≠ real patients.** LLM-vs-LLM loop gives an UPPER bound; frame
   results as "against a simulated patient." Patient and doctor share a provider
   (correlated blind spots). Report which model played the patient.
6. **Eval rigor:** set LLM_TEMPERATURE=0, repeat configs 3+× (LLM nondeterminism),
   don't over-claim model differences on small N, read no-RAG rows for model latency.
7. **PubMed query is basic** (ORs condition names) — can retrieve tangential articles.
   Verification step is one LLM scoring pass (appraisal/filtering, NOT truth-checking).
8. **Med-safety** is an LLM flag, not a drug DB (RxNorm/DrugBank) — "preliminary."
9. **Orchestration:** per-session load→process→save not atomic (race/lost-update);
   2 serial LLM calls/turn (guard+path latency); no auth/CORS on endpoints (frontend
   will be blocked until CORS added); SSE emits discrete events, not token streaming.

---

## 10. Build order — DONE through File 9

Done: Files 1, 2, 3, 4, 5, 6, 7, 7b, 8, 8b, 9 + PubMed + comparison + patient sim.
The original build order is fully complete. What remains is NOT in that list — see §11.

---

## 11. Remaining work (priority order) — START HERE

a. **[most defense-critical] Doctor-approval endpoints.** Small approval router +
   service methods: list pending reports, get one, approve/reject with notes; drive
   the existing `ReportStatus` state machine (DRAFT→PENDING_APPROVAL→APPROVED/REJECTED).
   Without this the central thesis claim can't be demoed. Build as a peer of the
   existing API routes; reuse VisitRepository (touches only visits).
b. **Real vignette set + live eval run.** Replace the 3 sample vignettes with a
   clinician-reviewed set (or a benchmark), run `compare`, get real ECE/Brier/acc/
   latency for the Results chapter. Resolves risks #3, #4.
c. **Frontend (web) + CORS.** Simple HTML/CSS/JS client of the API; add CORS or the
   browser blocks it. Needed to demo at all.
d. **Chapter 2 fixes + Ch1/Ch2 reconciliation** (§8, risks #2).
e. Later/stretch: a 2nd real path (QA — cheapest, proves the router) ; then voice,
   robot, image agent, face-ID, translation, Infermedica (validator, 1–2 calls/
   consult — seam only).

---

## 12. File manifest (50 .py files + requirements.txt)

```
app/core/{enums,state}.py
app/config/settings.py
app/llm/{base,openai_gateway}.py
app/persistence/{database,repositories,store}.py
app/safety/{rules,guard}.py
app/routing/{router,contract,classifier}.py
app/paths/diagnosis/{path,schemas,milestone,retrieval,pubmed}.py
app/execution/executor.py
app/orchestration/service.py
app/api/{app,routes,schemas}.py
app/evaluation/{metrics,vignettes,harness,patient,compare,run}.py
(+ __init__.py in every package)
tests/{test_state?,test_persistence?,test_llm?,fakes,test_rules?,test_guard?,
       test_router,test_diagnosis,test_executor,test_milestone,test_service,
       test_api,test_eval_metrics,test_eval_harness,test_pubmed,test_compare,
       test_patient}.py
requirements.txt
```
(Test files for Files 1–4 may be named differently in Ahmed's tree; the File 5–9 +
extras test names above are exact.)
