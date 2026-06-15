# Medical AI Consultation System — Project Instructions

## Overview

This is **medical_robot_V3**, an AI-powered medical consultation system built as a
multi-agent architecture coordinated through a **shared-state blackboard**. Agents
do not call each other — they communicate exclusively by reading from and writing
structured updates to the blackboard. This single rule is the foundation of the
entire design.

The system conducts clinical consultations: intake → interview → diagnosis →
evidence retrieval → report generation → doctor approval. It is designed to be
safe, auditable, and extensible to new clinical paths (treatment, Q&A, follow-up,
test review) without modifying existing ones.

**Stage**: Early incremental build. The core state models, persistence layer, and
LLM gateway are complete. The orchestrator, clinical paths, API layer, and PubMed
integration are planned but not yet built.

---

## Architecture

### Blackboard Pattern (the heart of the system)

Every agent receives a `ConsultationState` — the blackboard — which bundles three
tiers split by **lifetime**, not by feature:

| Tier | Class | Lifetime | Purpose |
|------|-------|----------|---------|
| Permanent | `PatientRecord` | Across all visits | Long-term medical memory |
| Per-visit | `VisitState` | One clinical encounter | Diagnostic working state |
| Ephemeral | `SessionState` | One chat session | Transcript, phase, loop guard |

Splitting by lifetime (not by path) is **deliberate**: any clinical path — diagnosis
today, treatment tomorrow — reads and writes the same three tiers.

### Layer Dependency (strict, one-directional)

```
config/settings.py  ← env-driven constants, nothing imports this module's consumers
core/enums.py       ← controlled vocabularies, zero dependencies
core/state.py       ← pure data models (Pydantic v2), depends only on enums
llm/base.py         ← provider-agnostic interface (stdlib only)
llm/openai_gateway.py ← only file that imports `openai`
persistence/database.py ← owns the aiosqlite connection + schema, no domain imports
persistence/repositories.py ← maps models ↔ rows, depends on database + state
persistence/store.py ← thin facade over the three repositories
```

**Do not introduce circular dependencies.** Lower layers must never import from
higher layers. The gateway knows nothing about domain models; the database knows
nothing about repositories.

---

## Conventions & Style

### Python

- **Python 3.12+** — use modern syntax: `X | Y` unions, `list[str]` (not `List[str]`).
- `from __future__ import annotations` at the top of every module (PEP 604 style).
- **Pydantic v2** for all data models. Use `model_dump_json()` / `model_validate_json()`
  for serialisation, never v1 methods (`.dict()`, `.json()`).
- `ConfigDict(validate_assignment=True)` on all blackboard models — agents mutate
  the blackboard in place, so writes must be validated at assignment time.
- Enums inherit from `str, Enum` so they serialise as plain strings and compare
  without `.value`.
- Type annotations on every function signature and class attribute. No `Any` unless
  the type is genuinely unknown or the schema is intentionally loose.
- Use `Field(default_factory=list)` for mutable defaults — never `= []`.

### Docstrings & Comments

- **Every module** starts with a file-level docstring explaining what it does and
  *why* (design rationale), not just *what*.
- **Every class and public method** has a docstring. Explain intent and
  non-obvious design choices, not obvious mechanics.
- Preserve all existing comments and docstrings. Do not remove or rewrite them
  unless they are factually wrong or the code they describe has changed.
- Use `# ──────` section dividers to group related declarations within a module.

### Configuration

- All env-driven configuration lives in `app/config/settings.py`.
- Component code reads these constants — **it never reads `os.environ` directly**.
- To change behaviour (model names, timeouts), edit `settings.py` or set the env
  var — never hard-code inside a component.
- API keys default to `""` (not crash-on-import) so tests can import the gateway
  package without a key. The real gateway validates the key in its constructor.

### Error Handling

- Domain-specific exception types: `LLMError` (gateway), `PersistenceError` (store).
- Wrap vendor exceptions so callers stay decoupled from the underlying SDK.
- Fail loudly and early — a bad write to the blackboard is a `ValidationError` at
  the point of assignment, never a silent corruption.

---

## Testing

### Test Runner

Tests use a **framework-light standalone runner** — each test file has a
`if __name__ == "__main__"` block that discovers `test_*` functions and runs them.
No pytest fixtures or markers. This keeps the test suite dependency-free and
runnable with just:

```bash
python -m tests.test_state
python -m tests.test_persistence
python -m tests.test_llm_gateway
```

Async tests are handled via `asyncio.run()` in the standalone runner.

### Test Doubles

- `tests/fakes.py` contains `FakeGateway` — a deterministic, offline
  implementation of `LLMGateway` that returns canned responses and records calls.
- **All path/agent tests must use `FakeGateway`**, never real OpenAI calls.
- Persistence tests use in-memory SQLite (`:memory:`) — no files on disk.

### What Tests Prove

Each test documents *why it matters architecturally*:
1. Construction and defaults are correct.
2. Bounded fields reject out-of-range values (data integrity).
3. `validate_assignment` catches bad writes at the moment of assignment.
4. JSON round-trips losslessly (`dump → load == original`) — persistence depends on this.
5. Enums serialise as plain strings.
6. Accessors the diagnostic path will rely on work correctly.

### Guarded / Optional Tests

Some tests are behind guards (e.g. `_HAS_OPENAI`, `OPENAI_API_KEY`). If a
dependency is not installed or a key is not set, the test prints a skip reason and
passes — it does not fail.

---

## Persistence

### Storage Strategy

Each tier is stored as **one row holding a JSON document** (the losslessly-serialised
Pydantic model) plus a few extracted columns used only for lookups and ordering
(foreign keys, timestamps). We do **not** normalise nested structures into separate
tables.

### Database

- **aiosqlite** with a single shared connection (sufficient for this system's load).
- Pragmas: `journal_mode=WAL`, `foreign_keys=ON`.
- Schema is idempotent (`IF NOT EXISTS`); no migration system yet.
- `Database.transaction()` provides atomic multi-tier saves with rollback on error.

### Repository Pattern

One repository per tier (`PatientRepository`, `VisitRepository`, `SessionRepository`).
Each exposes only the operations that tier needs. The `ConsultationStore` facade
composes all three for the common "load all → run → save all" pattern.

- Saves are **idempotent upserts** (`INSERT ... ON CONFLICT DO UPDATE`).
- Inside a `transaction()` block, individual saves do not commit — the transaction
  boundary owns the single commit.
- Foreign-key ordering is enforced: parents before children (patient → visit → session).

---

## LLM Gateway

### Interface (`LLMGateway`)

Three primitives — paths compose them as needed:

| Method | Returns | Use Case |
|--------|---------|----------|
| `complete_structured` | `dict[str, Any]` | Agents returning structured data (differential, next question) |
| `complete_text` | `str` | Prose generation (reports) |
| `stream_text` | `AsyncIterator[str]` | Patient-facing streamed reply |

The gateway is **pure infrastructure** — it returns plain dicts/strings, never domain
models. Callers validate into their own models.

### Model Tiers

Agents express intent, not model names:

| Tier | Intent | Default Model |
|------|--------|---------------|
| `ModelTier.FAST` | Cheap/low-latency turns | `gpt-4o-mini` |
| `ModelTier.REASONING` | Hard reasoning | `gpt-4o` |

Swapping the underlying model is a config change in `settings.py`.

### OpenAI Gateway

- **Only file that imports `openai`** — `app/llm/openai_gateway.py`.
- Centralises: model selection, timeout, retry loop (with linear backoff), error
  wrapping into `LLMError`, and token-usage logging.
- Streaming makes a single attempt (no retry) because partial output may already
  have been yielded.

---

## Planned Components (not yet built)

These are planned in the architecture but have no code yet. When building them,
follow the patterns already established:

- **Orchestrator** — turn executor that snapshots context, runs agents, and writes
  results back to the blackboard.
- **Clinical Paths** — diagnosis path (intake → interview → milestone → complete),
  with future treatment / Q&A / follow-up / test-review paths.
- **Intake Router** — classifies each patient turn into a `Route`.
- **Safety Guard** — red-flag check on every turn before routing.
- **Evidence Pipeline** — PubMed retrieval → ranking → synthesis (milestone phase).
- **Report Generator** — produces clinical report for doctor approval.
- **API Layer** — FastAPI + SSE for streaming, driven by lifespan events.

---

## Rules

1. **No agent-to-agent calls.** Agents communicate only through the blackboard.
2. **No `os.environ` reads outside `settings.py`.**
3. **No `openai` imports outside `openai_gateway.py`.**
4. **No business logic in state models.** `state.py` is pure data + small accessors.
5. **No I/O in state models.** Zero coupling to the database, OpenAI, or any framework.
6. **Imports are one-directional.** Lower layers never import from higher layers.
7. **Every module has a file-level docstring** explaining *what* and *why*.
8. **Tests must work offline.** Use `FakeGateway` and `:memory:` SQLite.
9. **Incremental build.** Dependencies are added to `requirements.txt` only when the
   code that uses them exists.
10. **Safety scales with stakes.** Convergence is gated on confidence AND risk tier —
    high-risk conditions require in-person confirmation regardless of model confidence.
