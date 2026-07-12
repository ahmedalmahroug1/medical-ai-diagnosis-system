# CLAUDE.md — project state & working rules (read this first)

> Authoritative current-state file for this project. `HANDOFF.md` is STALE (it describes the
> old build phase, wrong path `medical_ai/`, and wrong "nothing installed" environment) — ignore
> it. Persistent facts also live in the memory dir loaded as `MEMORY.md`.

## What this project is
The software **brain of a small bilingual (Arabic/English) medical-assistant robot**, built for
Ahmed Mahroug's graduation thesis (IT engineering, Sabratha, Libya). Two cooperating parts:
- a **Concierge** (`app/concierge/`) — an LLM agent that OWNS the patient conversation; the only
  persona the patient sees; bilingual; consults the engine via a facade with a SHARED
  interview-sufficiency decision.
- a **CDSS reasoning engine** — blackboard state (`app/core/state.py`, 3 tiers by lifetime),
  parallel DAG executor (`app/execution/`), provider-agnostic LLM gateway (`app/llm/`,
  OpenAI **or** local Ollama), router + peer-path contract (`app/routing/`), clinical paths
  (`app/paths/`: diagnosis+milestone, treatment, lab_review), safety layer (documented, disabled
  at runtime), persistence (SQLite), FastAPI+SSE API. Evaluation in `app/evaluation/` (DDXPlus).

The code is well-documented (each file explains WHY). The core build is DONE; current work is
**WRITING THE THESIS** plus two recent runtime additions (below).

## Runtime additions (web UIs + doctor approval + robot)
- **Robot** (`robot/`, a PARALLEL chat owns this): voice + face + `run_robot.py` driving the
  Concierge. This chat added `ConciergeAgent.preload()`/`snapshot()` (public seams) so the robot
  stops touching private fields.
- **Two web UIs** (`web/patient.html`, `web/doctor.html`, plain HTML/JS, served at `/ui` by
  FastAPI): a remote-patient Concierge chat and a doctor console.
- **Async clinician approval:** the patient is diagnosed + given medication immediately (saved
  PENDING_APPROVAL, no authority); the doctor approves/edits/rejects each diagnosis & prescription
  independently — the conversation never blocks. New `Prescription` model + `VisitState.
  prescriptions`; `app/api/doctor_routes.py`; `app/api/patient_routes.py`; one save wire
  `app/concierge/visit_writer.py` for BOTH robot and website. Full detail: memory
  `project-web-interfaces`. Run: `uvicorn app.api.app:app`.

## ⚠️ CRITICAL — results numbers (there are NO approved numbers yet)
**Ahmed admitted (2026-07-06) that ALL current thesis result numbers are FABRICATED** — he
edited them under time pressure. The REAL measured finding was the opposite of what the thesis
claims: the full system scored WORSE than the raw/bare LLM, and the system WITHOUT RAG beat the
system WITH RAG. See memory `thesis-approved-results` (authoritative) + `project-results-recovery-plan`.

Consequences — treat as hard rules:
- **NO results number is approved.** Every table in Ch6 (EN+AR), `RESULTS_MASTER.md`,
  `RESULTS_SUMMARY.md`, and the old memories is FABRICATED or superseded — never cite any of them
  as evidence, never build a claim on them.
- Do NOT use open-book, Infermedica, gpt-5.4, or closed/open-KB numbers anywhere.
- **NEVER fabricate a number.** If a chapter needs one, it does NOT exist yet — say so; do not invent.
- The mission is the RECOVERY RUN: get genuinely strong, honest DDXPlus interview-mode numbers
  (raw / sys / fusion / max), then rebuild Ch6 from those. Runner: `run_eval_suite.py`
  (resume-safe; floor recovers the differential when working_dx fails; ensemble ⇒ run on Ollama).
  OpenAI quota is exhausted (`openai-quota-exhausted`) → use Groq (skip the too-weak
  llama-3.1-8b: it scores 0% top-1 even raw) or local Ollama (qwen3:14b). Report closed-36 AND
  open-world numbers with the honesty caveats. Rebuild Ch6 ONLY after real numbers exist.

## Thesis state (thesis/ folder)
**TITLE (approved, verbatim):** "Design and Implementation of an Intelligent Medical Robot with a
Retrieval-Augmented Clinical Decision Support System." The thesis is framed as a COMPLETE robot
(brain + embodiment), NOT "the software brain" — see the re-framing note below.

**SEVEN** English chapters are built as `.docx`, all on the **Sabratha standard** (A4, 3 cm margins;
body Calibri 12 / 1.5 / justified; headings Cambria; AUTO-NUMBERED via injected multilevel
numbering; captions "Figure C-n"/"Table C-n"; AUTHOR–YEAR citations, not IEEE; figures are real
PNGs drawn with Pillow). New order (file ← script):
- 1 Intro `Chapter_1_Introduction.docx` ← `make_ch1_docx.py`
- 2 Lit Review `Chapter_2_Literature_Review.docx`
- 3 System Design `Chapter_3_System_Design.docx`
- 4 Implementation `Chapter_4_Implementation.docx`
- 5 **The Robot Platform** `Chapter_5_Robot.docx` ← `make_ch5_robot_docx.py` (+ `make_ch5_robot_figures.py`)
- 6 Results `Chapter_6_Results.docx` ← `make_ch5_docx.py` (still named ch5, builds ch6, `ChapterDoc(6)`)
- 7 Conclusion `Chapter_7_Conclusion.docx` ← `make_ch6_docx.py` (still named ch6, builds ch7, `ChapterDoc(7)`)
- Full assembly: `Thesis_Full.docx` (front matter + auto TOC + Lists + 7 chapters via docxcompose).
- ⚠️ Script-name vs chapter-number mismatch is intentional (avoided churn): `make_ch5_docx.py`→ch6,
  `make_ch6_docx.py`/`make_ch6_figures.py`→ch7. `_thesis_style.WORD` now goes to SEVEN.

**Robot re-framing (DONE this session):** the robot embodiment (vision/voice/motion) is presented
as **fully designed, implemented, integrated, demonstrable** — NOT "staged/future". Honesty rule
(everywhere): only the RAG-CDSS is quantitatively evaluated (DDXPlus approved numbers); the robot
is NOT "hardware evaluated / experimentally validated / tested on hardware" — its on-device
validation is future work (Ch7). Compute wording rule (verbatim everywhere): "The robot software
is designed to execute on a Raspberry Pi 5 and can also run on a development laptop during
implementation." Robot grounded in `robot/` (face.py ArcFace+FaceRegistry, stt.py Whisper, tts.py
edge-tts, motor.py MotorController+ESP32/PCA9685 protocol `S<id> <angle>`/`A`/`PING→PONG`).

Build pipeline (re-run any of these to rebuild):
- `thesis/_thesis_style.py` — shared `ChapterDoc` builder (page, styles, auto-numbering, tables,
  figures, code listings, references). Also `equation()` (numbered display eq, Cambria Math,
  right-tabbed "(C-n)", optional "where" note), `algorithm()` (numbered pseudocode block,
  line-numbered, bold keywords), and `photo()` (loads from `thesis/photos/`). `_thesis_ar.py`
  mirrors all three (equations/pseudocode stay LTR; captions/notes Arabic RTL).
- `thesis/make_chN_docx.py` — content per chapter. `thesis/make_chN_figures.py` — Pillow figures.
- `thesis/make_thesis.py` — title, ABSTRACT EN/AR, ABBREVIATIONS, CHAPTERS, FIGURES/TABLES, merge
  all seven + front matter → `Thesis_Full.docx`.

**Equations / algorithms / figures / photos (added 2026-07-05, both EN + AR):** the thesis now has
**6 numbered equations** (Ch4: sufficiency gate 4-1, risk floor 4-2, med-safety set-logic 4-3;
Ch5: ArcFace cosine distance 5-1 + recognition/threshold 5-2 with τ≈0.68; Ch6: top-k accuracy 6-1),
**2 algorithm blocks** (Ch4: DAG scheduler 4-1, interview turn + sufficiency gate 4-2), a **Ch1
system-overview figure** (`fig1_1_overview.png` ← new `make_ch1_figures.py`), a **Ch6 retrieval-delta
figure** (`fig5_4_retrieval_delta.png`, RAG−noRAG per rank, pure arithmetic on the approved tables —
NOT a new measurement), and a **Ch5 "Physical Realization" section with 6 real-photo slots**
(Figures 5-4…5-9). All grounded in code (executor.py, milestone.py closure_floor=0.6, treatment
_safety_flags, face.py τ≈0.68, metrics.py). ⚠️ **The 6 robot photos are PLACEHOLDERS** in
`thesis/photos/` — Ahmed must shoot the real photos and drop them in with the SAME filenames
(`photo_1_full_robot.png` … `photo_6_consultation.png`). `python thesis/make_photo_placeholders.py`
prints the shot list and (re)writes a placeholder only for a still-missing file (never overwrites a
real one). Then rebuild `make_ch5_robot_docx.py`/`_ar.py` + `make_thesis*.py`.

**Arabic translation (for Ahmed to verify wording): COMPLETE (2026-06-27).** `thesis/_thesis_ar.py`
(RTL `ArDoc` builder) + `thesis/make_chN_ar.py` (ALL SEVEN: `make_ch1_ar`, `make_ch2_ar`,
`make_ch3_ar`, `make_ch4_ar`, `make_ch5_robot_ar`, `make_ch6_ar`, `make_ch7_ar`) +
`thesis/make_thesis_ar.py` → `Thesis_Full_AR.docx`. Matches the English edition: new title + robot
framing, full Arabic front matter (title/committee/authorization/dedication/acks/auto-TOC/LoF/LoT/
abbreviations/الملخص), 7 chapters, ONE consolidated REFERENCES list. Verified: 7 H1, 60 H2, 101 H3,
55 captions, 22 figures, 13 tables, approved numbers identical, Pi-wording + ESP32/PCA9685 present,
old "software-brain" title gone. Conventions: code listings stay English (LTR); figures are the
English PNGs with Arabic captions; section/figure/table/listing numbers are MANUAL (Western digits,
e.g. "4.2", "الشكل 4-1", "قائمة 4-1") and match the English numbering; technical terms (LLM, RAG,
DDXPlus, ESP32, PCA9685, FastAPI, SQLite…) kept in Latin. Rebuild: run each `make_chN_ar.py` then
`make_thesis_ar.py` (env `THESIS_AR_OUT` if the file is locked). STILL Ahmed's: fill the `[...]`
front-matter placeholders, F9 to build the TOC, and verify the Arabic wording reads naturally.

## Pending decisions (Ahmed's call — do NOT change unilaterally)
- **Ch1 & Ch3 vs approved numbers: RESOLVED (2026-06-26).** All claims relying on non-approved
  numbers were removed and re-grounded in the approved interview-mode results: §1.2 open-book
  ("complete account ≫ interview") → the approved finding (System+RAG > raw LLM interview);
  §1.2/§1.4/§1.6 "external commercial baseline / published results" (Infermedica) → "interview
  mode, three configs, two models"; §1.6 + §3.11 "interaction bottleneck identified by measurement"
  → design-rationale wording. Grep-verified: no `open-book`/`commercial baseline`/`external
  baseline`/`published results`/`bottleneck identified by measurement`/`Infermedica` remain in
  `Thesis_Full.docx`. Approved result numbers in the Results tables unchanged.
- **Chapter titles:** Ch3/Ch4 use descriptive names ("System Design", "Implementation"); the
  template names are "Theoretical Study" / "Practical Study". Not yet decided.
- **References + front matter: DONE.** References are now ONE consolidated alphabetical list at the
  end (source `thesis/_references.py`; per-chapter `c.references(...)` removed from ch1/2/5;
  `make_thesis.py` appends it after the last chapter (now ch7)). Front matter is built by
  `make_thesis.py:build_front`
  (title page, committee decision, authorization, dedication, acknowledgements, auto TOC, lists of
  figures/tables/abbreviations, authored ABSTRACT EN + الملخص AR). Personal bits are `[...]`
  placeholders (department, supervisor, committee names, year, dedication/ack text) for Ahmed to fill.

## Working rules
Brutally honest, no flattery; push back on real design issues. Ground EVERYTHING in the actual
code and Ahmed's approved numbers — never invent. Built from scratch (no LangChain/CrewAI).
Python + FastAPI + Pydantic v2 + SQLite; OpenAI or local Ollama. SafetyGuard stays DISABLED at
runtime per Ahmed's policy (documented future layer; Concierge never calls it).

## Environment (Windows)
Python 3.12. Installed: pydantic, openai, aiosqlite, fastapi, httpx, Pillow, python-docx,
docxcompose, pypdf. **No Word/LibreOffice** → cannot render .docx to a preview image (verify docx
structure programmatically; Ahmed opens in Word). **No Node.** Arabic fonts present (Arial).

## Security
SafetyGuard disabled at runtime (policy). Infermedica API keys were leaked in chat earlier —
they should be rotated (see `project-infermedica-baseline` memory).
