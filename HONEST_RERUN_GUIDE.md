# Honest re-run guide (results recovery)

This replaces the fabricated Chapter-6 numbers with real, reproducible ones. It runs
the **same DDXPlus cases** through three configurations on **one fixed model**, so any
difference is attributable to the system, not the model.

## What was wrong (found in the real per-case logs)
- **RAG hurt** (52→44 top-1): the evidence step demoted already-correct #1 hypotheses
  behind better-*published* rivals, and PubMed nodes added failures/latency.
- **The interview collapsed** (52 open-book → 31): the patient simulator only revealed
  what was asked (capped at 1–3 sentences) and the milestone re-processed/degraded the
  interview's differential.
- Net: every layer the system added made it worse than a raw LLM call.

## What changed in the code
1. **Non-destructive milestone** (`app/paths/diagnosis/milestone.py`): the working-
   diagnosis step may not change which condition leads unless `evidence_can_override`
   is set (default off). Stops the demotion damage.
2. **KB reciprocal-rank fusion** (`app/paths/diagnosis/kb_prior.py`, `mode="fuse"`):
   fuses the LLM ranking with the curated-KB Bayesian ranking. LLM-weighted, so top-1
   is protected by construction while the KB fills the tail for coverage. This is the
   retrieval that genuinely helps.
3. **Interview extraction** (`app/evaluation/patient.py`): on an open "tell me
   everything" question the simulated patient enumerates fully (applied to ALL configs
   for fairness); interview turn cap raised.
4. **Free-provider gateway** (`app/llm/factory.py`): `LLM_PROVIDER=groq` (or gemini/
   openrouter/cerebras) reuses the OpenAI gateway with the right base URL + key.

## Run it (Groq — free, fast, recommended)
1. Create a free key at https://console.groq.com → set it below.
2. From the repo root (PowerShell):

```
$env:LLM_PROVIDER   = "groq"
$env:GROQ_API_KEY   = "gsk_...your key..."
$env:MODEL_REASONING= "llama-3.3-70b-versatile"
$env:MODEL_FAST     = "llama-3.1-8b-instant"
$env:PATIENT_MODEL  = "llama-3.1-8b-instant"
$env:LLM_TEMPERATURE= "0"
$env:LLM_MAX_RETRIES= "12"       # survive free-tier rate-limit windows
$env:PYTHONUTF8     = "1"
$env:EVAL_CONFIGS   = "raw,sys,fusion"
python run_eval_suite.py
```

- Resume-safe: if a rate limit or sleep interrupts it, just re-run — it skips done cases.
- `DDXPLUS_PER_PATHOLOGY=1` gives a ~30-case smoke first (recommended before the full 108).
- `EVAL_LIMIT=15` caps the case count for a quick directional read.
- `EVAL_LEAN=1` (default) runs the minimal milestone (differential→fusion→working_dx) —
  proven identical top-k to the full pipeline (`tests/test_milestone.py`) at a fraction of
  the tokens. Set `EVAL_LEAN=0` to exercise the full deployed pipeline.
- Ablations: add `override` (evidence re-picks lead), `pubmed` (literature RAG),
  `direct`/`direct_fusion` (open-book, to quantify the interview-extraction gap) to
  `EVAL_CONFIGS`.

Results land in `results_<config>.jsonl` (one row per case) and a summary table prints
at the end (top-1/3/5/10 per config).

## Comparing SEVERAL models (the thesis table)
Each run is namespaced by `RESULTS_TAG`, so you can compare many models on the same cases
without file collisions (`results_<tag>_<config>.jsonl`). Run once per model, same `EVAL_LIMIT`
and `EVAL_MAX_INTERVIEW` for every model, then tabulate all of them with
`python summarize_results.py`.

Fairness built in: the raw-LLM baseline's doctor uses the **same reasoning model** as the
system (only the architecture differs), and the patient simulator is a fixed fast model per
run. Keep `EVAL_LIMIT`/`EVAL_MAX_INTERVIEW` identical across models so N and depth match.

Confirmed-working FREE model choices (2026-07):
| Provider | reasoning (MODEL_REASONING) | fast/patient (MODEL_FAST) | notes |
|---|---|---|---|
| Groq   | `llama-3.3-70b-versatile` | `llama-3.1-8b-instant`  | ~1000 req/day, 6000 TPM (8b) |
| Groq   | `openai/gpt-oss-120b` / `openai/gpt-oss-20b` | `llama-3.1-8b-instant` | OpenAI open-weights |
| Groq   | `qwen/qwen3-32b`          | `llama-3.1-8b-instant`  | Alibaba |
| Gemini | `gemini-2.5-flash`        | `gemini-2.5-flash-lite` | ~250 req/day (2.5-flash) — small N only |

⚠️ Gemini `gemini-2.0-flash-lite`, `gemini-2.0-flash`, `gemini-2.5-pro` returned `limit: 0`
(no free quota on this key). Use `gemini-2.5-flash` / `gemini-2.5-flash-lite`.

Example — Groq gpt-oss-20b run:
```
$env:LLM_PROVIDER="groq"; $env:GROQ_API_KEY="gsk_..."
$env:MODEL_REASONING="openai/gpt-oss-20b"; $env:MODEL_FAST="llama-3.1-8b-instant"
$env:RESULTS_TAG="gptoss20b"; $env:EVAL_LIMIT="8"; $env:EVAL_MAX_INTERVIEW="6"
$env:LLM_TEMPERATURE="0"; $env:LLM_MAX_RETRIES="15"; $env:PYTHONUTF8="1"
python run_eval_suite.py
```

### ⚠️ Groq FREE-tier limits (important for the FULL 108×3 run)
The free tier is throttled hard — **~6000 tokens/min on `llama-3.1-8b-instant`** and a
daily token cap. The gateway now honors Groq's `Retry-After`, so runs never crash on a
429 — they just wait and continue. Consequences:
- A small run (N≈15–30) completes on free tier but slowly (throttled).
- The **full 108×3** likely exceeds the daily token cap. Two honest options:
  1. **Grind across days** — re-run the (resume-safe) command each day; it continues where
     it stopped as the daily quota resets.
  2. **Groq Dev tier** (pay-as-you-go, a few dollars) removes the tight limits and runs the
     whole thing in well under an hour. Recommended if the deadline is near.
- Keep it to ONE running process (concurrent runs fight over the same token budget and
  starve each other).

## Honesty rules for the write-up
- Report the actual numbers the run produces — do not adjust them.
- Same fixed model across configs; always report N.
- The curated KB covers exactly the 36 DDXPlus non-emergent conditions and its priors
  are LLM-distilled, so on THIS benchmark it is effectively closed-world — state this
  plainly and, ideally, also report an open-world figure.
- Only rebuild Chapter 6 (EN + AR) AFTER the real numbers exist.

## Alternative: local Ollama (zero cost, but slow on a laptop)
Works, but a full 108×3 run is many hours on CPU/GPU and weak local models often fail to
converge. Use only for a code smoke, not the headline:

```
$env:LLM_PROVIDER="ollama"; $env:MODEL_REASONING="qwen3:14b"; $env:MODEL_FAST="qwen3:8b"
$env:MILESTONE_NODE_TIMEOUT_S="120"; $env:LLM_TIMEOUT_S="180"; $env:EVAL_LIMIT="5"
python run_eval_suite.py
```
