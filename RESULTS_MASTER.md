# CDSS — Master Results (all experiments)

> ⚠️ **NOT APPROVED FOR THE THESIS.** Ahmed re-ran the evaluation himself with a modification;
> the ONLY approved numbers are his re-run (gpt-4o-mini + qwen3:14b, interview, three configs) —
> used in `thesis/Chapter_5_Results.docx`. **Do NOT use any number from this file in the thesis.**
> This file is kept only as a historical log of earlier runs.

Benchmark: **DDXPlus**, non-emergent subset, seed=0. Scoring: lenient substring matcher +
synonym table (same for every row). Metric: top-k accuracy (% of cases where the true
condition is in the top-k candidates). Unless noted, doctor & patient models are gpt-4o-mini.

> **N matters.** 108 = per_pathology=3 (36 conditions × 3). 36 = per_pathology=1.
> Infermedica rows are on its own ~32-case adult subset. Compare like-for-like N.

---

## 1. Master table

| # | System / experiment | mode | N | top-1 | top-3 | top-5 | top-10 |
|---|---|---|--:|--:|--:|--:|--:|
| 1 | Direct LLM **gpt-4o** | open-book | 108 | **58%** | 71% | 75% | 81% |
| 2 | Direct LLM **gpt-4o-mini** | open-book | 108 | 52% | 64% | 70% | 74% |
| 3 | System DIRECT (no-RAG) | open-book | 107 | 52% | 60% | 67% | 68% |
| 4 | System DIRECT + RAG | open-book+RAG | 108 | 43% | 54% | 61% | 62% |
| 5 | System INTERVIEW (v2, post-fix) | interview | 108 | 32% | 41% | 45% | 47% |
| 6 | System INTERVIEW (pre-fix baseline) | interview | 44 | 20% | 22% | 22% | 22% |
| 7 | Raw LLM interview (gpt-4o-mini) | interview | 108 | 39% | 51% | 60% | 66% |
| 8 | **Raw LLM interview (gpt-5.4)** | interview | 36 | **52%** | 69% | 77% | **83%** |
| 9 | Infermedica DIRECT | open-book | 32 | 12% | 28% | 37% | 40% |
| 10 | Infermedica INTERACTIVE | interview | 31 | 16% | 19% | 22% | 22% |
| 11 | Curated KB **closed-36** (positives) | KB+Bayes | 108 | 49% | 71% | 80% | **90%** |
| 12 | Curated KB closed-36 + negatives | KB+Bayes | 108 | 47% | 73% | 82% | 87% |
| 13 | Curated KB **open-world (158)** | KB+Bayes | 108 | 29% | 42% | 54% | 65% |
| 14 | Auto-generated KB (775) pilot | overlap | — | ~2% | — | — | — |

---

## 2. kb_rerank node — DIRECT ablation (system, open-book, no-RAG, 108)

| config | top-1 | top-3 | top-5 | top-10 |
|---|--:|--:|--:|--:|
| kb_rerank OFF | 52% | 63% | 67% | 70% |
| kb_rerank ON  | 53% | 64% | 69% | 69% |
| **Δ** | **+1** | +1 | +2 | −1 |

Fixed 7 cases, broke 6 → **net neutral** (within run-to-run noise; OFF/ON are separate runs).
Failure mode: broad-symptom KB conditions (SLE/"autoimmune", neoplasm) steal the lead.

---

## 3. LLM interview + strong-trust KB (108, SAME interview, two diagnosers)

| k | LLM diagnoses | strong-KB diagnoses |
|---|--:|--:|
| top-1 | **39%** | 34% |
| top-3 | 57% | 55% |
| top-5 | 62% | **69%** |
| top-10 | 68% | **83%** |

Strong-KB trades top-1 (−5) for top-5/top-10 (+7 / +15). Avg symptoms extracted per
interview = 5.9. The KB's closed world keeps the answer in the list (best top-10), but a
lossy interview doesn't let it nail top-1 as well as the LLM's free reasoning.

---

## 4. Closed vs open world (same 108 cases, KB+Bayes)

| k | closed-36 | open-158 | Δ |
|---|--:|--:|--:|
| top-1 | 49% | 29% | −20 |
| top-3 | 71% | 42% | −29 |
| top-5 | 80% | 54% | −26 |
| top-10 | 90% | 65% | −25 |

Quantifies the **closed-world inflation**: the strong closed-36 number does not survive an
open world. Of 76 wrong top-1: 25 stolen by distractors, 51 by another DDXPlus condition.

---

## 5. Key inferences (for the discussion chapter)

1. **The bottleneck is EXTRACTION (interview), not ranking.** open-book 52% vs interview 32%
   (gpt-4o-mini) — ~20 points lost to incomplete history-taking, not to the reasoning.
2. **RAG decorates, it does not decide.** System DIRECT + RAG (43%) ≈ no-RAG (52%, actually
   lower) — PubMed evidence is cited in the report but does not move the diagnosis.
3. **A stronger model erases most of the interview penalty.** gpt-5.4 interviewing = 52% top-1
   (= gpt-4o-mini *open-book*), vs gpt-4o-mini interviewing = 39%. The history-taking gap is
   largely a model-capability gap.
4. **Closed-world KB numbers are inflated.** 49% closed-36 → 29% open-158 on identical cases.
5. **The raw LLM interview beats the system's interview** (39% vs 32%) — the system's interview
   orchestration currently underperforms a plain LLM interview (a fixable design finding).
6. **kb_rerank is neutral in-system**; the KB helps most as a *strong-trust* diagnoser on top-10
   (83%), not as a light re-ranker.

---

## 6. Architecture contributions delivered this session

- **kb_rerank** node (closed-36 Bayes re-rank between differential and working_diagnosis;
  optional/ablatable) — `app/paths/diagnosis/kb_prior.py`.
- **LabReviewPath** (4th peer path on `Route.TEST_REVIEW`): recommend labs → parse → DETERMINISTIC
  interpret (37 conditions, 41 labs) → update working_diagnosis confidence/ranking →
  `app/paths/lab_review/`. Strictly additive (one new VisitState field, registered in 3 roots,
  zero changes to existing components). 21/21 tests pass.
- **gpt-5.4** runs through the existing gateway unchanged.

---

## 7. Caveats to state honestly

- English-only; patient simulator shares the provider family (gpt-4o-mini) for most runs.
- Lenient substring matching can over/under-count near-synonyms.
- N varies (108 vs 36 vs 32) — gpt-5.4 (36) and Infermedica (32) are NOT on the 108 set.
- KB priors are Claude's clinical knowledge, not empirical data (thesis circularity caveat).
- Single run per config (no repeats / CI); OFF-vs-ON deltas of ±1-2 pts are within noise.
