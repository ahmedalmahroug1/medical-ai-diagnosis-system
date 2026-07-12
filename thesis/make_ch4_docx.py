# -*- coding: utf-8 -*-
"""
thesis/make_ch4_docx.py
-----------------------
Chapter 4 (Implementation / "Practical Study") -> thesis/Chapter_4_Implementation.docx.
Sabratha standard, auto-numbered headings, two figures, two tables, and four code listings
quoting the real implementation. Run: python thesis/make_ch4_docx.py
"""
from __future__ import annotations
import os
from _thesis_style import ChapterDoc, CHK

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "Chapter_4_Implementation.docx")

U = lambda s: (s, False)   # upright segment (operators, digits, function names)
V = lambda s: (s, True)    # variable segment (italic)

c = ChapterDoc(4, "IMPLEMENTATION")

# 4.1 Introduction
c.h(2, "Introduction")
c.body("This chapter describes how the design presented in Chapter 3 was realized as working "
       "software. Where Chapter 3 explained what each architectural element is and why it exists, "
       "this chapter explains how it was built: the technology stack and the rationale behind it, "
       "the organization of the source code into layered packages, and the concrete "
       "implementation of each element — the blackboard state models, the parallel task-graph "
       "executor, the provider-agnostic model gateway, the router and its peer-path contract, the "
       "diagnostic interview loop and its evidence milestone, the treatment and laboratory-review "
       "paths, the Concierge conversation owner, the persistence layer, the application "
       "programming interface, and the safety layer. Short excerpts of the actual source code are "
       "included throughout to illustrate the key implementation patterns rather than to reproduce "
       "the codebase in full.")
c.body("Four principles, established in Chapter 3, recur in the implementation and are worth "
       "stating once at the outset because they explain many of the concrete choices that follow.")
c.numbered([
    ("Dependence on abstractions, not providers.", "No component constructs a language-model "
     "client, reads an environment variable, or opens a database connection directly. Each such "
     "concern sits behind an interface, and the concrete implementations are assembled in a single "
     "composition root. This is what allows the model provider to be switched, and the whole "
     "system to be tested, by changing one place rather than many."),
    ("Determinism for the safety-critical decisions.", "Wherever a wrong value could cause harm — "
     "the risk floor on a working diagnosis, the medication-safety cross-check, the interpretation "
     "of a laboratory value, the approval gate on a report or prescription — the decision is taken "
     "by fixed code, not delegated to the language model, so it cannot be altered by a model that "
     "is having a bad turn."),
    ("Additive extension.", "New capabilities are added as independent units that read and write "
     "the same shared state and register through the same contracts, without modifying existing "
     "components. The treatment path, the laboratory-review path, the knowledge-base re-ranking "
     "layer, and the Concierge itself were all added this way."),
    ("Offline, deterministic testability.", "Because every component depends on the gateway "
     "interface, the entire clinical logic can be exercised with a fake gateway that returns "
     "scripted responses, with no network, no key, and no cost — which is what makes the "
     "evaluation of the following chapters repeatable."),
], key="ch4principles")
c.body("The remainder of the chapter follows the layers from the bottom up: the technology stack "
       "and project structure first, then the infrastructure (state, executor, gateway), then the "
       "coordination layer (router and paths), then the Concierge, and finally persistence, the "
       "interface, the safety layer, configuration, and testing.")

# 4.2 Technology stack
c.h(2, "Technology Stack and Tooling")

c.h(3, "Language, Runtime, and the Asynchronous Model")
c.body("The system is implemented in Python and built from scratch, without an agent or "
       "orchestration framework, so that every architectural decision is explicit in the codebase "
       "rather than hidden inside a third-party library. The choice of an asynchronous "
       "(asyncio) programming model follows directly from the nature of the workload: a "
       "consultation is dominated not by computation but by waiting for input/output, "
       "specifically the network round-trips to a language model. An asynchronous runtime lets the "
       "process do useful work, or simply remain responsive, while those calls are in flight, and, "
       "more importantly, it lets the independent steps of the evidence pipeline proceed "
       "concurrently rather than one after another.")
c.body("Concurrency in the system is therefore cooperative, not thread-based. The parallel "
       "evidence milestone is expressed as a set of coroutines scheduled by the executor described "
       "in Section 4.5, which launches every ready step at once and reacts to whichever finishes "
       "first using the standard library's first-completed waiting primitive. Because the "
       "concurrency is cooperative and confined to the executor, the rest of the code reads as "
       "ordinary sequential logic and is not burdened with locks, which keeps the clinical "
       "components simple to reason about and to test.")

c.h(3, "Libraries and Their Roles")
c.body("The dependency set is deliberately small, and each dependency earns its place. Data "
       "modelling and validation rely on Pydantic v2; persistence uses SQLite through the "
       "asynchronous aiosqlite driver; language-model access is provided by either the OpenAI "
       "software development kit or a local Ollama daemon reached over its native HTTP interface "
       "with the httpx client; and the web interface is built with FastAPI, served by Uvicorn, "
       "with token streaming provided by sse-starlette. The main components of the technology "
       "stack and their roles are summarized in Table 4-1.")
c.table(1, "Technology stack and its role in the system.",
        ["Area", "Technology", "Role in the system"],
        [
            ["Language and concurrency", "Python, asyncio",
             "Asynchronous per-turn pipeline and parallel evidence fan-out"],
            ["Data modelling and validation", "Pydantic v2",
             "Blackboard models, JSON round-tripping, validation on assignment"],
            ["Persistence", "SQLite via aiosqlite",
             "Per-session storage of the three state tiers"],
            ["Language models", "OpenAI SDK / local Ollama",
             "Two interchangeable gateway providers (cloud and local)"],
            ["Web interface and streaming", "FastAPI, Uvicorn, sse-starlette",
             "HTTP endpoints and server-sent-event token streaming"],
            ["HTTP client", "httpx",
             "Ollama native API and external literature retrieval"],
        ],
        [4.0, 4.0, 7.0],
        body_size=10, hdr_size=10, center_data_from=99)

c.h(3, "Dependency Inversion as an Implementation Discipline")
c.body("A single discipline underlies the whole implementation: every component depends on an "
       "abstraction rather than on a concrete provider. No component imports the OpenAI library "
       "directly, reads an environment variable directly, or constructs a database connection "
       "directly. Language-model access goes through the gateway interface of Section 4.6; "
       "configuration is read from one settings module; and the database connection is owned by a "
       "single class and handed to the repositories. The concrete implementations are wired "
       "together in exactly one place, the composition root of the application described in "
       "Section 4.14.")
c.body("This discipline has two concrete payoffs that recur throughout the chapter. First, the "
       "model provider can be changed from a hosted model to a local one by selecting a different "
       "gateway in the composition root, with no edit to any clinical component. Second, the same "
       "substitution point allows the real gateway to be replaced, in tests, by a fake that "
       "returns scripted responses, which is what makes the entire clinical logic verifiable "
       "offline. The cost of the discipline is a little extra indirection; the benefit is that the "
       "two hardest things to do to a running system — swap an external dependency and test it in "
       "isolation — each become a one-line change.")

# 4.3 Project structure
c.h(2, "Source-Code Organization")

c.h(3, "The Layered Package Structure")
c.body("The source code is organized into a single Python package, app, whose sub-packages "
       "correspond directly to the architectural layers described in Chapter 3. The packages are "
       "grouped into three bands by responsibility, as shown in Figure 4-1. An interface band "
       "contains the web interface (app.api), the Concierge (app.concierge), and the evaluation "
       "harness (app.evaluation) — the three ways a caller reaches the system. A coordination band "
       "contains the per-turn orchestrator (app.orchestration), the router (app.routing), and the "
       "clinical paths (app.paths). An infrastructure band contains the shared state (app.core), "
       "the executor (app.execution), the model gateway (app.llm), the safety layer (app.safety), "
       "and persistence (app.persistence). Each package is small and has a single responsibility, "
       "so a reader looking for, say, the medication-safety overlay knows it lives in the "
       "treatment path and nowhere else.")
c.figure("fig4_1_packages.png", 1, "Source-code package structure of the system.", width_cm=14.5)

c.h(3, "Dependency Direction and the Composition Root")
c.body("Dependencies point downward only: an infrastructure package never imports a coordination "
       "or interface package, and a coordination package never imports the interface band. This "
       "keeps the dependency graph acyclic, which has a practical rather than a merely aesthetic "
       "value — each layer can be compiled, imported, and tested without dragging the layers above "
       "it into the test. The shared state in app.core, in particular, imports nothing from the "
       "rest of the system at all: it is pure data, with no dependency on the gateway, the "
       "database, or any framework, which is why every other layer can depend on it freely.")
c.body("Because no component constructs its own dependencies, something must construct them; that "
       "something is the composition root. There is one for the running application, which builds "
       "the concrete gateway, registers the clinical paths with the router, and opens the single "
       "database connection (Section 4.14), and a parallel one in the test fixtures, which builds "
       "the same object graph with a fake gateway and an in-memory database. The clinical code is "
       "identical in both; only the root differs. This is the single seam at which the system is "
       "configured for production or for test, and keeping it to one place is what prevents the "
       "wiring from leaking into the components.")

# 4.4 Blackboard models
c.h(2, "The Blackboard State Models")
c.body("The shared state is the heart of the architecture: every path and layer coordinates by "
       "reading from and writing structured updates back to it, and no component ever calls "
       "another component directly. It is implemented as a set of Pydantic v2 models in the "
       "app.core package, a package that, by design, imports nothing else from the system and "
       "contains no input/output and no business logic. This section describes how those models "
       "are built and the properties the implementation guarantees.")

c.h(3, "The Base Model and Validation on Assignment")
c.body("Every model in the system inherits from a small base class whose only job is to turn on "
       "validation on assignment, shown in Listing 4-1. This matters because the blackboard is "
       "mutated in place: a path does not rebuild the state, it writes individual fields back as "
       "it learns. With validation on assignment enabled, an illegal write — a confidence outside "
       "the unit interval, a value of the wrong type — fails at the exact moment of assignment "
       "with a clear error, rather than being stored silently and surfacing later as a confusing "
       "downstream bug. The models are deliberately not frozen; the blackboard is meant to be "
       "mutable, and the guarantee that a component sees a stable view during its own run is "
       "provided by the executor, which snapshots the context it passes to each task, not by "
       "making the data immutable here.")
c.body("Because the models are ordinary Pydantic models, they serialize losslessly to and from "
       "JSON for free. The persistence layer relies on this directly: it stores each tier as JSON "
       "and reconstructs it with the model's own validation, so there is no separate "
       "object-relational mapping layer to keep in step with the models.")

c.h(3, "Constrained and Enumerated Domain Types")
c.body("Two techniques keep illegal states unrepresentable. The first is a single constrained "
       "numeric type, Confidence, an annotated float bounded to the closed interval from zero to "
       "one, declared once and reused everywhere a probability appears — on a hypothesis, on the "
       "working diagnosis, on an evidence item's quality score. Declaring the bound once means it "
       "is enforced identically everywhere and can never drift between fields. Listing 4-1 shows "
       "the base class, the constrained type, and the working-diagnosis model that uses it.")
c.code(1, "Constrained types and validation on assignment in the blackboard models.",
       [
           'Confidence = Annotated[float, Field(ge=0.0, le=1.0)]',
           '',
           'class _Base(BaseModel):',
           '    model_config = ConfigDict(validate_assignment=True)',
           '',
           'class WorkingDiagnosis(_Base):',
           '    condition: str',
           '    confidence: Confidence            # validated to [0, 1] on every write',
           '    risk_tier: RiskTier',
           '    reasoning: str',
           '    differential: list[Hypothesis] = Field(default_factory=list)',
           '    evidence: list[EvidenceItem] = Field(default_factory=list)',
           '    confirmation_pathway: str = ""',
       ])
c.body("The second technique is a set of string-valued enumerations that serve as the controlled "
       "vocabulary shared by every layer. Instead of passing bare strings such as “emergency” or "
       "“approved”, which a typo could silently corrupt, the router, the safety check, the paths, "
       "persistence, and the interface all speak in the enumerated types summarized in Table 4-2. "
       "Each inherits from the string type, so it still serializes to a plain string in JSON and "
       "compares equal to its literal value, combining the safety of an enumeration with the "
       "convenience of a string. Several of these vocabularies encode a clinical policy directly: "
       "the risk tier gates whether a diagnosis may be closed at all, and the report status is the "
       "state machine of the doctor-approval gate.")
c.table(2, "The controlled-vocabulary enumerations shared across the system.",
        ["Enumeration", "Values", "Role"],
        [
            ["Route", "diagnosis, treatment, qa, follow_up, test_review, unknown",
             "Which clinical path handles a turn"],
            ["DiagnosticPhase", "intake, interview, milestone, complete, escalated",
             "Position within the diagnosis state machine"],
            ["TriageLevel", "emergency, urgent, routine",
             "Output of the red-flag safety check"],
            ["RiskTier", "low, moderate, high, critical",
             "Harm-if-wrong tier; gates closure"],
            ["ReportStatus", "draft, pending_approval, approved, rejected",
             "State machine of the approval gate"],
            ["MessageRole", "patient, doctor_ai, system",
             "Author of a transcript message"],
            ["Sex", "male, female, other, unknown",
             "Demographic relevant to reasoning"],
        ],
        [3.2, 6.6, 4.2],
        body_size=9, hdr_size=9, center_data_from=99)

c.h(3, "The Three Lifetime Tiers")
c.body("The state is split into three tiers, but the axis of the split is lifetime, not feature. "
       "A PatientRecord is permanent and survives across every visit; a VisitState is one clinical "
       "encounter, persisted when the visit ends so the patient can return to it; and a "
       "SessionState is one conversation session, the most ephemeral tier. Splitting by lifetime "
       "is deliberate and is what keeps the model from multiplying: lifetime is independent of "
       "which clinical path is running, so the very same three tiers serve diagnosis today and "
       "treatment, follow-up, or test review tomorrow, with a new path simply reading and writing "
       "different fields rather than introducing state of its own. Figure 4-2 shows the three "
       "tiers, the value objects they are composed from, and the per-turn bundle that groups them.")
c.figure("fig4_3_blackboard.png", 2, "The three blackboard tiers, the value objects they are "
         "composed from, and the per-turn ConsultationState bundle.", width_cm=15.0)
c.body("Each tier is composed from small value objects that are themselves validated models: a "
       "Hypothesis carries a condition, a confidence, and the findings for and against it; a "
       "RecommendedTest records which hypotheses it would discriminate, so test recommendation is "
       "principled rather than a generic checklist; a WorkingDiagnosis carries its calibrated "
       "confidence, its harm-if-wrong tier, the differential it emerged from, and the concrete "
       "pathway that would confirm it. Listing 4-2 shows the headers of the three tiers and the "
       "small accessors they expose, such as the active-medications view used by the "
       "medication-safety check and the top-hypothesis used by the sufficiency gate.")
c.code(2, "The three lifetime tiers (headers and representative fields).",
       [
           'class PatientRecord(_Base):          # TIER 1 — permanent',
           '    patient_id: str',
           '    age: int | None = None',
           '    sex: Sex = Sex.UNKNOWN',
           '    chronic_conditions: list[str] = Field(default_factory=list)',
           '    medications: list[Medication] = Field(default_factory=list)',
           '    allergies: list[Allergy] = Field(default_factory=list)',
           '    visit_history: list[PastVisitSummary] = Field(default_factory=list)',
           '',
           '    @property',
           '    def active_medications(self) -> list[Medication]:',
           '        return [m for m in self.medications if m.active]',
           '',
           'class VisitState(_Base):             # TIER 2 — per encounter',
           '    visit_id: str; patient_id: str',
           '    route: Route = Route.UNKNOWN',
           '    chief_complaint: str | None = None',
           '    differential: list[Hypothesis] = Field(default_factory=list)',
           '    lab_results: dict[str, float] = Field(default_factory=dict)',
           '    working_diagnosis: WorkingDiagnosis | None = None',
           '    report: Report | None = None',
           '    prescriptions: list[Prescription] = Field(default_factory=list)',
           '',
           'class SessionState(_Base):           # TIER 3 — per session',
           '    session_id: str; patient_id: str; visit_id: str',
           '    phase: DiagnosticPhase = DiagnosticPhase.INTAKE',
           '    transcript: list[Message] = Field(default_factory=list)',
           '    interview_iterations: int = 0   # loop guard for the sufficiency gate',
       ])

c.h(3, "The Per-Turn ConsultationState Bundle")
c.body("A component does not receive three separate tiers; it receives one ConsultationState, "
       "which bundles exactly one of each tier into the single object handed to it for a turn. "
       "This bundle is the unit of work: it is reconstructed from persistence at the start of "
       "every turn and written back when the turn ends. Bundling the tiers gives a component "
       "everything it may legitimately read — the permanent record, the current visit, and the "
       "live session — through one handle, while still keeping the three lifetimes distinct "
       "underneath so that persistence can store each at its own cadence.")

c.h(3, "Additive, Migration-Free Extension")
c.body("Because each tier is persisted as JSON and every field has a default, the state model can "
       "grow without a database migration: a record written before a field existed is loaded with "
       "that field at its default value, and no schema change is required. This is not a "
       "theoretical property but the mechanism by which the system was actually extended. The "
       "laboratory-results dictionary on the visit was added for the laboratory-review path; the "
       "structured prescriptions list was added for the doctor-approval workflow; and a "
       "loosely-typed image-findings field is reserved as a seam for future image analysis. Each "
       "was a purely additive change: existing visits continued to load unchanged, and no existing "
       "component had to be modified to tolerate the new field. This is the state-level expression "
       "of the additive-extension principle that the rest of the system follows.")

# 4.5 Executor
c.h(2, "The Parallel Task-Graph Executor")
c.body("The executor in the app.execution package is the engine that drives the parallel evidence "
       "milestone. It is deliberately domain-agnostic and depends only on the standard library: it "
       "knows nothing about hypotheses, evidence, or the gateway. A caller supplies a set of tasks "
       "and an opaque shared state object; the executor runs the tasks as a dependency graph with "
       "maximum safe parallelism and returns a structured report. This separation is what lets the "
       "clinical milestone be expressed as plain data — a list of tasks — and what lets the "
       "scheduler itself be tested exhaustively in isolation.")

c.h(3, "The Task and Outcome Value Objects")
c.body("A task is an immutable value object carrying a unique name (under which its result is "
       "stored), an asynchronous callable, its required dependencies, its optional dependencies, "
       "and an optional per-task timeout. The distinction between required and optional "
       "dependencies is the crux of the design and is examined below. When a task runs it receives "
       "a context holding the shared state and the results of the dependencies that succeeded, and "
       "it returns an outcome that records its status — succeeded, failed, timed out, or skipped — "
       "together with its result or error and its duration. These types are shown in Listing 4-3.")
c.code(3, "The executor's task and outcome value objects (excerpt).",
       [
           'class TaskStatus(str, Enum):',
           '    OK = "ok"; FAILED = "failed"; TIMEOUT = "timeout"; SKIPPED = "skipped"',
           '',
           '@dataclass(frozen=True)',
           'class Task:',
           '    name: str',
           '    run: TaskFn                       # async (TaskContext) -> result',
           '    deps: tuple[str, ...] = ()        # REQUIRED: if any fails, this is skipped',
           '    optional_deps: tuple[str, ...] = ()  # BEST-EFFORT: never blocks or skips',
           '    timeout: float | None = None',
           '',
           '@dataclass(frozen=True)',
           'class TaskOutcome:',
           '    name: str',
           '    status: TaskStatus',
           '    result: Any = None',
           '    error: BaseException | None = None',
           '    duration_s: float | None = None',
       ])
c.body("The outcomes of a whole run are collected into an execution report that offers safe "
       "queries: whether a named task succeeded, its result or a supplied default if it did not, "
       "and the list of failures. The default-returning accessor is deliberate — it lets a "
       "consumer ask for an optional source's result without having to guard for its absence, "
       "which keeps the milestone's synthesis code free of defensive branching.")

c.h(3, "Up-Front Graph Validation")
c.body("Before any task runs, the executor validates the entire graph and raises if it is "
       "malformed: a duplicate task name, a dependency on a task that does not exist, a task that "
       "depends on itself, or a dependency cycle. This is a deliberate separation of two kinds of "
       "failure. A malformed graph is a programming error in how the milestone was assembled, and "
       "it is surfaced immediately, before execution, as an exception; a task failing at run time "
       "is an operational event, and it is recorded and reported, never raised. Cycle detection is "
       "a standard three-colour depth-first search that reports the offending cycle by name, shown "
       "in Listing 4-4.")
c.code(4, "Cycle detection during up-front graph validation (excerpt).",
       [
           'def _check_acyclic(self, index):',
           '    WHITE, GREY, BLACK = 0, 1, 2',
           '    colour = {name: WHITE for name in index}',
           '',
           '    def visit(name, stack):',
           '        colour[name] = GREY; stack.append(name)',
           '        for dep in index[name].all_dep_names():',
           '            if colour[dep] == GREY:        # back-edge -> cycle',
           '                cycle = stack[stack.index(dep):] + [dep]',
           '                raise ExecutionError("Dependency cycle: " + " -> ".join(cycle))',
           '            if colour[dep] == WHITE:',
           '                visit(dep, stack)',
           '        stack.pop(); colour[name] = BLACK',
           '',
           '    for name in index:',
           '        if colour[name] == WHITE:',
           '            visit(name, [])',
       ])

c.h(3, "The Scheduling Loop")
c.body("Execution proceeds as a loop over a set of pending tasks. On each pass the executor "
       "collects every task whose dependencies are now decided and whose required dependencies all "
       "succeeded, launches all of them concurrently, and then waits for whichever finishes first "
       "using the standard library's first-completed primitive. Processing completions one at a "
       "time, as they arrive, means a task becomes eligible the instant its last dependency "
       "finishes, rather than at the end of some fixed round; the schedule is therefore as "
       "parallel as the dependency graph allows. Listing 4-5 shows the core of the loop, and "
       "Figure 4-3 shows the lifecycle a single task moves through.")
c.code(5, "The executor's scheduling loop (excerpt).",
       [
           'async def run(self, tasks, *, state=None) -> ExecutionReport:',
           '    index = self._validate(tasks)          # raises on a malformed graph',
           '    outcomes, pending, running = {}, set(index), {}',
           '    while pending or running:',
           '        ready = self._resolve_skips_and_collect_ready(pending, outcomes, index)',
           '        for name in ready:                 # launch every ready task at once',
           '            ctx = TaskContext(state=state, results=self._collect_results(...))',
           '            running[asyncio.create_task(self._run_one(index[name], ctx))] = name',
           '        if running:',
           '            done, _ = await asyncio.wait(running, return_when=FIRST_COMPLETED)',
           '            for handle in done:            # _run_one never raises',
           '                outcomes[running.pop(handle)] = handle.result()',
           '    return ExecutionReport(outcomes=outcomes)',
       ])
c.body("Algorithm 4-1 states the same scheduler abstractly, independent of the Python. Its two "
       "defining properties are visible in the structure: skips are resolved to a fixed point "
       "before each launch, so a whole branch below a failed required dependency disappears in one "
       "pass; and the loop waits for the first task to finish rather than for a whole round, so a "
       "task becomes eligible the instant its last dependency completes.")
c.algorithm(1, "Parallel dependency-graph execution (the evidence-milestone scheduler).", [
    "Input: tasks T, each with dependencies; a subset of them REQUIRED; an optional time bound",
    "Output: an outcome for every task — succeeded, failed, timed out, or skipped",
    "validate T; reject a missing dependency or a dependency cycle",
    "pending <- all tasks in T;  running <- empty;  outcomes <- empty",
    "while pending is not empty or running is not empty do",
    "    repeat                                    // resolve skips to a fixed point",
    "        for each task t in pending whose dependencies are all decided do",
    "            if a REQUIRED dependency of t did not succeed then",
    "                outcomes[t] <- skipped;  remove t from pending",
    "    until no new skip was produced",
    "    ready <- every task in pending whose dependencies all succeeded",
    "    for each task t in ready do               // launch the whole ready set at once",
    "        remove t from pending",
    "        start t concurrently, passing its dependencies' results as context",
    "        add t to running",
    "    if running is not empty then",
    "        wait for the FIRST running task to finish        // not for a whole round",
    "        t* <- that task;  outcomes[t*] <- its result (success, failure, or timeout)",
    "        remove t* from running",
    "return outcomes",
])
c.figure("fig4_4_executor.png", 3, "The lifecycle of one task in the executor: a pending task "
         "becomes ready and runs, or is skipped when a required dependency does not succeed.",
         width_cm=14.5)

c.h(3, "Failure Semantics and Skip Propagation")
c.body("Failure handling is graceful by design: a task that fails or times out does not cancel "
       "its siblings. The required-versus-optional distinction governs what happens to the tasks "
       "that depended on it. A task whose required dependency did not succeed is marked skipped "
       "without running, and because a skip can in turn deprive another task of a required "
       "dependency, skips cascade — the executor re-resolves them until the set is stable, so a "
       "whole branch downstream of a failure is cleanly skipped in one pass. A task that named the "
       "failed task only as an optional dependency, by contrast, still runs; it simply does not "
       "receive that result. This is precisely the mechanism that lets the evidence milestone "
       "proceed to synthesis on whatever literature sources succeeded when another source times "
       "out. The worker that runs a single task is written so that it never raises — it converts "
       "success, exception, and timeout alike into an outcome value — which is what lets the "
       "scheduling loop treat every completion uniformly.")

c.h(3, "Timeouts and the Execution Report")
c.body("Each task may bound its own runtime, and a timeout cancels only that task, never the run. "
       "When the loop ends, the executor returns the execution report, one outcome per task, and "
       "stops there: it never decides what a failure means clinically. That decision is left "
       "entirely to the caller. The milestone inspects the report — which sources returned, "
       "whether re-ranking ran, whether the differential node succeeded — and decides how to "
       "synthesize the working diagnosis from what is available. Keeping the policy in the caller "
       "and the mechanism in the executor is what allows the same scheduler to run the clinical "
       "milestone and, unchanged, to be driven by adversarial graphs in its own unit tests.")

# 4.6 Model gateway
c.h(2, "The Provider-Agnostic Model Gateway")
c.body("All language-model access in the system passes through a single interface in the app.llm "
       "package. This is the seam introduced as a principle in Section 4.2.3, realized concretely: "
       "the interface defines what a gateway does, and the provider-specific code lives behind it, "
       "so that no clinical component ever names a model, holds an API key, or knows which vendor "
       "is answering.")

c.h(3, "The Interface and Model Tiers")
c.body("The interface exposes three primitives, and clinical components compose them as needed: a "
       "structured completion that returns a single parsed JSON object, a plain-text completion "
       "that returns one answer, and a streamed-text completion that yields the answer chunk by "
       "chunk for the patient-facing reply. Crucially, a caller does not name a concrete model; it "
       "names a model tier — a fast tier for cheap conversational turns and extraction, and a "
       "reasoning tier for diagnosis and evidence synthesis — and the gateway maps that tier to a "
       "concrete model. An agent therefore expresses intent (“this is cheap turn-taking” versus "
       "“this is hard reasoning”), and swapping the underlying model becomes a configuration "
       "change rather than a code edit. The interface and its model tiers are shown in Listing 4-6. "
       "It depends only on the standard library and the Pydantic library itself, and knows nothing "
       "of the domain models: it returns plain dictionaries and strings, which callers validate "
       "into their own schemas.")
c.code(6, "The provider-agnostic gateway interface and its model tiers.",
       [
           'class ModelTier(str, Enum):',
           '    FAST = "fast"            # cheap/low-latency: turns, extraction',
           '    REASONING = "reasoning"  # most capable: diagnosis, synthesis',
           '',
           'class LLMGateway(ABC):',
           '    @abstractmethod',
           '    async def complete_structured(self, *, system, user,',
           '                                  history=None, model=None) -> dict: ...',
           '    @abstractmethod',
           '    async def complete_text(self, *, system, user, ...) -> str: ...',
           '    @abstractmethod',
           '    def stream_text(self, *, system, user, ...) -> AsyncIterator[str]: ...',
       ])

c.h(3, "The Typed-Completion Helper")
c.body("Built on top of the structured primitive is one convenience method, complete_typed, which "
       "makes a structured call and then validates the returned dictionary into a caller-supplied "
       "Pydantic schema, raising a single uniform error if it does not match. This is deliberately "
       "a concrete method on the base class rather than one re-implemented per gateway: defining "
       "it once means the parsing-and-error policy can never drift between the hosted gateway and "
       "the test fake, and any new gateway inherits it automatically. It is the single place in "
       "the system where a schema mismatch becomes a clean error, so every component that needs "
       "typed output — the interview reasoner, the milestone nodes, the Concierge extractor — gets "
       "the same behaviour for free. The raw dictionary primitive remains available underneath for "
       "the rare caller that must inspect or repair the output before validating.")

c.h(3, "The OpenAI Gateway")
c.body("The first concrete implementation is backed by the OpenAI API, and it is the only module "
       "in the entire system that imports the OpenAI library. This single choke point is what "
       "centralizes the cross-cutting concerns that, in an earlier design, had been scattered "
       "across the agents: the mapping from tier to concrete model name, the request timeout, a "
       "retry loop with linear backoff, the uniform wrapping of the provider's errors into the "
       "system's own error type, and token-usage logging for cost visibility. The retry policy is "
       "handled here, in one place, and logged, rather than being split with the software "
       "development kit's own retries, as Listing 4-7 shows. Only the non-streaming calls retry; a "
       "failed stream cannot be retried cleanly because partial output may already have reached the "
       "caller, so a stream makes a single attempt and surfaces failure as the same uniform error.")
c.code(7, "The OpenAI gateway's logged retry loop (excerpt).",
       [
           'async def _complete(self, messages, tier, *, json_mode):',
           '    model_name = self._resolve(tier)',
           '    attempts = self._max_retries + 1',
           '    for attempt in range(1, attempts + 1):',
           '        try:',
           '            resp = await self._client.chat.completions.create(',
           '                model=model_name, messages=messages,',
           '                temperature=self._temperature,',
           '                **({"response_format": {"type": "json_object"}}',
           '                   if json_mode else {}))',
           '            self._log_usage(model_name, resp.usage, attempt)',
           '            return resp.choices[0].message.content or ""',
           '        except OpenAIError as exc:',
           '            last_exc = exc                       # logged, then retried',
           '            if attempt < attempts:',
           '                await asyncio.sleep(self._backoff * attempt)',
           '    raise LLMError(f"LLM call failed after {attempts} attempt(s): {last_exc}")',
       ])

c.h(3, "The Ollama Gateway")
c.body("The second implementation is a full peer of the first: it runs local models served by an "
       "Ollama daemon, with no API key and no per-call cost, and because it implements the same "
       "interface, every component works against it unchanged. It speaks the daemon's native HTTP "
       "interface rather than an OpenAI-compatible shim, which gives first-class access to "
       "grammar-constrained JSON output and to streaming, and depends only on the httpx client "
       "already in the project. Two details make local models usable in practice. First, because "
       "the installed model names are not known in advance, empty tier settings are resolved from "
       "the models actually installed — discovered by running the Ollama listing command, with a "
       "fallback to the daemon's own tags endpoint — assigning the smallest installed model to the "
       "fast tier and the largest to the reasoning tier. Second, because small local models are "
       "less reliable than a hosted model at emitting clean JSON, every structured call requests "
       "JSON-formatted output and a rescue step recovers a valid object from output that wraps it "
       "in prose, code fences, or reasoning traces before giving up. This gateway is what allows "
       "the same system to be evaluated against a local model in Chapter 6.")

c.h(3, "The Factory and the Fake Gateway")
c.body("Because no component constructs a gateway, a factory does. It selects the provider once, "
       "from a single configuration setting, and imports the chosen implementation lazily so that "
       "importing the package never requires the OpenAI library or an API key, and selecting one "
       "provider never imports the other. A composition root, or the evaluation harness, calls the "
       "factory; everything else receives the resulting gateway through the interface. A third "
       "implementation exists only for tests: a fake gateway that returns scripted responses and "
       "records every call it receives. Because the clinical components depend on the interface, "
       "substituting this fake lets the entire clinical logic be exercised with no network, no "
       "key, and no cost — the property the testing strategy of Section 4.17 rests on.")

# 4.7 Router and peer-path contract
c.h(2, "The Router and the Peer-Path Contract")
c.body("Above the infrastructure sits the coordination layer, whose job is to decide which "
       "clinical path handles a turn and to let paths hand control to one another without ever "
       "referring to one another directly. This is the same discipline the blackboard imposes on "
       "state, applied now to control flow: paths coordinate through a contract and a single "
       "deciding authority, the router, never by calling each other.")

c.h(3, "The Path Contract and Transitions")
c.body("Every clinical path implements one small abstract base: it declares the single route it "
       "handles and exposes one asynchronous handle method that takes the patient's turn and the "
       "blackboard and returns a result. The result carries two things: the patient-facing reply "
       "and a transition — the path's request about what should happen next. A transition is one "
       "of exactly three kinds. A path may ask to stay active for the next turn, the common case "
       "of an interview still in progress; it may switch, declaring itself done and naming the "
       "route that should take over; or it may suspend, pausing itself to let another path run "
       "before control returns. These are constructed through factory methods that enforce the "
       "invariant that a switch or suspend must name a route while a stay must not, as shown in "
       "Listing 4-8.")
c.code(8, "The peer-path contract: transitions as requests, and the path interface.",
       [
           'class Transition:                 # a path\'s request about what happens next',
           '    @classmethod',
           '    def stay(cls): ...            # keep this path active next turn',
           '    @classmethod',
           '    def switch(cls, route): ...   # hand off to `route`, this path is done',
           '    @classmethod',
           '    def suspend(cls, route): ...  # run `route`, resume this path later',
           '',
           'class Path(ABC):',
           '    @property',
           '    @abstractmethod',
           '    def route(self) -> Route: ...        # the one route it handles',
           '    @abstractmethod',
           '    async def handle(self, *, turn: str,',
           '                     state: ConsultationState) -> PathResult: ...',
       ])
c.body("The decisive design choice is that a transition is a request, not an action: a path never "
       "imports, constructs, or calls another path; it returns a transition naming a route, which "
       "is a pure enumeration value, and the router performs the actual switch. This is what stops "
       "a multi-path system from degenerating into paths calling paths. The transition and result "
       "are frozen dataclasses rather than blackboard models, because they are per-turn control "
       "flow — produced by a path and consumed immediately by the router, never persisted. The one "
       "piece of transition state that genuinely outlives a turn, namely where to resume after a "
       "suspend, lives on the blackboard instead, on the visit.")

c.h(3, "The Intent Classifier")
c.body("When no path is already active and none is waiting to resume, the router must decide which "
       "path a fresh turn belongs to. This classification sits behind its own interface, with a "
       "production implementation that makes a single fast-tier model call and a deterministic "
       "fake used in tests. The classifier is shown only the routes that actually have registered "
       "paths, each with a one-line description, so it can never name a path the router cannot "
       "service. Its stance when unsure is deliberately conservative: if the model fails, or "
       "returns anything that is not one of the available routes, the classifier returns the "
       "unknown route, and the router turns that into a short clarifying question rather than "
       "dispatching to an arbitrary path. Mis-routing a patient is treated as worse than asking "
       "them to say a little more.")

c.h(3, "Route Determination and Transition Application")
c.body("The router resolves the handling route in a fixed order of preference: if a registered "
       "path is already active it continues, so an interview is never interrupted mid-stream; "
       "otherwise, if a suspended path is waiting to resume it resumes; otherwise the turn is "
       "classified afresh. Once a path has handled the turn, the router translates the returned "
       "transition into blackboard updates — a stay keeps the same path active, a switch makes the "
       "named route active and clears any pending resume because the episode is over, and a "
       "suspend makes the interim route active while leaving the resume target the suspending path "
       "already wrote in place. The router is built against a registry of peers with no privileged "
       "default: there is structurally no root path it falls back to, which is the concrete "
       "guarantee that the diagnosis path, registered like any other, never becomes the de facto "
       "centre of the system.")

# 4.8 Diagnosis path
c.h(2, "The Diagnosis Path")
c.body("The diagnosis path is the first and deepest clinical path, and yet it is an ordinary "
       "peer: it implements the same path contract as every other path and registers with the "
       "same router, with no special status. It operates at two speeds — a cheap interview loop "
       "that handles the large majority of turns, and a run-once evidence milestone, described in "
       "Section 4.9, that fires once the interview converges.")

c.h(3, "The One-Call Interview Loop")
c.body("Most turns are handled by a single structured model call that performs all four steps of "
       "the cheap step at once: it updates the running understanding of the case, refreshes the "
       "working differential, judges whether enough has been gathered, and chooses the next "
       "question. Performing the four together in one call is precisely what makes the loop cheap "
       "relative to the milestone's fan-out — “cheap” here means one model call per turn, not the "
       "cheapest model. In fact the loop uses the reasoning tier by default, because the loop "
       "maintains a differential and judges sufficiency on real clinical input, where the quality "
       "of the answer matters more than shaving latency. Listing 4-9 shows the core of the turn: the "
       "single call, the write of the model's differential onto the blackboard, and the gate that "
       "decides whether to ask again or converge.")
c.code(9, "The diagnosis interview loop: one structured call, then the gate (excerpt).",
       [
           'async def handle(self, *, turn, state) -> PathResult:',
           '    session = state.session',
           '    if session.phase is DiagnosticPhase.MILESTONE:',
           '        return await self._run_milestone(state)',
           '',
           '    session.interview_iterations += 1',
           '    result = await reason_over_context(self._gateway,',
           '            system_prompt=_SYSTEM_PROMPT,',
           '            context=self._build_user_prompt(turn, state), model=self._model)',
           '    state.visit.differential = result.hypotheses      # write to blackboard',
           '',
           '    top = max((h.confidence for h in result.hypotheses), default=0.0)',
           '    hit_cap = session.interview_iterations >= self._max_iterations',
           '    model_ready = result.sufficient and top >= self._confidence_floor',
           '    if model_ready or hit_cap:                         # deterministic gate',
           '        session.phase = DiagnosticPhase.MILESTONE',
           '        return await self._run_milestone(state)',
           '    session.phase = DiagnosticPhase.INTERVIEW',
           '    return PathResult(reply=result.next_question or _FALLBACK_QUESTION)',
       ])
c.algorithm(2, "One interview turn with the deterministic sufficiency gate.", [
    "Input: the current turn, and the blackboard state s (session, visit, patient)",
    "Output: the next question to ask, or a transfer of control to the milestone",
    "if s.session.phase = MILESTONE then",
    "    return RunMilestone(s)",
    "s.session.interview_iterations <- s.session.interview_iterations + 1",
    "r <- ReasonOverContext(gateway, SYSTEM_PROMPT, BuildContext(turn, s))   // one model call",
    "s.visit.differential <- r.hypotheses                                    // write to blackboard",
    "top <- max{ h.confidence : h in r.hypotheses }   (0 if the differential is empty)",
    "hitCap <- s.session.interview_iterations >= maxIterations",
    "modelReady <- r.sufficient and top >= confidenceFloor        // model opinion is advisory",
    "if modelReady or hitCap then                                  // deterministic gate",
    "    s.session.phase <- MILESTONE",
    "    return RunMilestone(s)",
    "s.session.phase <- INTERVIEW",
    "return r.next_question (or a fallback question)",
])

c.h(3, "The Deterministic Sufficiency Gate")
c.body("The model returns its own opinion on whether the interview is sufficient, but that "
       "opinion is treated as advisory; the actual decision is made by a deterministic gate "
       "layered on top of it, and this is the safety-relevant part of the loop. The gate applies "
       "two rules. A confidence floor refuses to converge while the leading hypothesis is weak, so "
       "the system does not stop interviewing merely because the model is impatient. An iteration "
       "cap guarantees the loop can never run forever: once the cap is reached the path converges "
       "regardless of the model, and because the milestone is itself confidence- and risk-aware, "
       "the result in that case is an honest recommendation to take a test or see a clinician "
       "rather than a falsely confident closure. Control passes to the milestone only when the "
       "model calls the case sufficient and the leading hypothesis clears the floor, or when the "
       "cap forces the issue. Equation 4-1 states the gate precisely.")
c.equation(1, [
    U("converge  ⟺  ("), V("s"), U(" ∧ "), V("top"), U(" ≥ "), V("θ"), U(")  ∨  ("),
    V("n"), U(" ≥ "), V("n"), U("ₘₐₓ"), U(")"),
], note="where s is the model's advisory sufficiency flag, top the highest confidence in the "
        "current differential, θ the confidence floor below which the interview never converges, "
        "n the number of interview iterations so far, and nₘₐₓ the iteration cap; when the cap "
        "forces convergence the risk-aware milestone yields an honest recommendation rather than "
        "a confident closure.")

c.h(3, "The Interview Output Schema")
c.body("The single call is parsed and validated into a transient schema that carries one turn's "
       "worth of reasoning: the running understanding, the chief complaint, the updated "
       "differential, the sufficiency flag and its rationale, and the next question. Two "
       "properties make the parse robust against an imperfect model. It reuses the domain "
       "hypothesis type directly, so the model's differential lands on the visit with no "
       "translation step. And every field has a default — most importantly the sufficiency flag "
       "defaults to false — so a model that omits a field never accidentally forces an unwanted "
       "convergence. The schema is shown in Listing 4-10.")
c.code(10, "The transient schema parsed from the interview call.",
       [
           'class IntakeResult(BaseModel):',
           '    understanding: str = ""',
           '    chief_complaint: str | None = None',
           '    hypotheses: list[Hypothesis] = Field(default_factory=list)',
           '    sufficient: bool = False          # default False: never forces closure',
           '    sufficiency_rationale: str = ""',
           '    next_question: str | None = None',
       ])

# 4.9 Evidence milestone
c.h(2, "The Evidence Milestone")
c.body("When the interview converges, the milestone runs exactly once. It turns the gathered "
       "differential into a calibrated, risk-gated working diagnosis and a draft report awaiting "
       "clinician approval. It is built as a dependency graph handed to the executor of "
       "Section 4.5, so its independent steps run concurrently, and its structure realizes the "
       "design illustrated in Figure 3-5.")

c.h(3, "Assembling the Task Graph at Run Time")
c.body("The graph is not fixed; it is assembled on each run from the milestone's configuration. "
       "Three core nodes are always present — consolidate the differential, recommend "
       "discriminating tests, and check medication safety — and run concurrently because each "
       "depends only on the differential. The literature-retrieval sub-pipeline is added only when "
       "retrieval sources are configured, and the knowledge-base re-ranking node only when a "
       "knowledge base is supplied, so the very same code runs the system with retrieval on or "
       "off. Each node is an asynchronous method that reads its inputs from the blackboard and "
       "from the results of its dependencies, makes its own structured call against a node-specific "
       "schema, and writes its contribution back. Only the differential node is load-bearing: "
       "appraisal and synthesis always succeed, returning empty when there is no evidence, so a "
       "working diagnosis is produced whether retrieval ran or not, and if the differential itself "
       "fails the milestone degrades to advising a clinician rather than guessing. Listing 4-11 "
       "shows the assembly.")
c.code(11, "Assembling the evidence-milestone task graph for the executor (excerpt).",
       [
           'def _build_tasks(self) -> list[Task]:',
           '    tasks = [',
           '        Task("differential", self._node_differential),',
           '        Task("test_rec",  self._node_test_rec,  deps=("differential",)),',
           '        Task("med_safety", self._node_med_safety, deps=("differential",)),',
           '    ]',
           '    wd_deps = ["differential", "evidence_synthesis", "med_safety"]',
           '    if self._retrievers:                      # RAG sub-pipeline (optional)',
           '        tasks.append(Task("query_plan", ..., deps=("differential",)))',
           '        tasks.append(Task("evidence:<src>", ..., deps=("differential",),',
           '                          optional_deps=("query_plan",)))',
           '        tasks.append(Task("evidence_appraise", ..., deps=("differential",),',
           '                          optional_deps=tuple(evidence_names)))',
           '        tasks.append(Task("evidence_synthesis", ...,',
           '                          deps=("differential", "evidence_appraise")))',
           '    if self._kb_rerank is not None:',
           '        tasks.append(Task("kb_rerank", ..., deps=("differential",)))',
           '        wd_deps.append("kb_rerank")',
           '    tasks.append(Task("working_diagnosis", ..., deps=tuple(wd_deps),',
           '                      optional_deps=("test_rec",)))',
           '    tasks.append(Task("report", ..., deps=("working_diagnosis",),',
           '                      optional_deps=("med_safety", "test_rec")))',
           '    return tasks',
       ])
c.h(3, "The Core Nodes")
c.body("The three core nodes establish the clinical picture the rest of the milestone reasons "
       "over. The differential node makes a careful pass over the whole interview and produces a "
       "consolidated, honestly ranked differential, instructed to carry forward the interview's "
       "leading hypotheses rather than silently re-anchoring on the chief complaint. The "
       "test-recommendation node lists the few investigations that would best discriminate the "
       "leading hypotheses, each recording which hypotheses it separates, so the suggestion is "
       "principled rather than a generic panel. The medication-safety node flags interactions, "
       "contraindications, and allergy risks against the patient's own recorded medications and "
       "allergies. Each writes its contribution back to the blackboard for the nodes downstream "
       "and for the report.")

c.h(3, "The Retrieval Sub-Pipeline")
c.body("When retrieval sources are configured, the milestone runs an agentic "
       "retrieval-augmented sub-pipeline rather than a single naive search. A query-planning node "
       "turns each leading hypothesis into a focused query designed to confirm or distinguish it; "
       "only hypotheses whose prior clears a minimum are searched, which deliberately avoids "
       "spending a query on a hypothesis the interview has all but ruled out — the failure mode in "
       "which high-quality but irrelevant literature about a barely-considered condition is "
       "mistaken for diagnostic support. Each configured source then retrieves against the planned "
       "queries, with the planner as an optional dependency so that retrieval falls back to a "
       "broad search if planning failed. An appraisal node reads each retrieved paper on its own, "
       "fanned out concurrently up to a fixed concurrency cap, judging population fit first and "
       "extracting the one concrete diagnostic finding the paper contributes. Finally a synthesis "
       "node combines those findings into a brief organized by hypothesis. That brief, not the raw "
       "abstracts, is what grounds the working diagnosis, so the literature can move the conclusion "
       "only through a specific, patient-matched finding. Appraisal and synthesis always succeed, "
       "returning empty when there is no evidence, which is what lets the working-diagnosis node "
       "depend on synthesis whether retrieval is on or off.")

c.h(3, "The Knowledge-Base Re-Ranking Node")
c.body("Between the differential and the working diagnosis sits an optional re-ranking node that "
       "blends the model's differential with a prior computed from a curated disease knowledge "
       "base. It only re-orders the hypotheses the model already proposed and never introduces a "
       "new one, and conditions outside the knowledge base keep their model confidence. Because "
       "the node is added only when a knowledge base is supplied, it can be switched on or off "
       "without any other change, which is exactly what makes it the ablatable layer whose "
       "contribution is isolated in the evaluation of Chapter 6.")

c.h(3, "The Working Diagnosis and the Deterministic Risk Floor")
c.body("The working-diagnosis node chooses the single most likely conclusion from the "
       "differential, using the re-ranked differential when re-ranking ran and the raw one "
       "otherwise, and asks the model for a calibrated confidence, a harm-if-wrong tier, concise "
       "reasoning, and a concrete confirmation pathway. On top of whatever the model returns, the "
       "node applies a deterministic safety floor that does not depend on the model behaving well, "
       "shown in Listing 4-12: when the harm-if-wrong tier is high or critical, or the confidence "
       "falls below the closure floor, a concrete confirmation pathway is mandatory, and the node "
       "fills in a safe default — see a clinician in person — if the model omitted one. The system "
       "therefore never closes a consequential case by asserting a diagnosis alone.")
c.code(12, "The deterministic risk floor on the working diagnosis (excerpt).",
       [
           'result = await self._gateway.complete_typed(WorkingDiagnosisResult, ...)',
           '',
           '# Deterministic floor: high stakes or low confidence REQUIRE a',
           '# concrete confirmation pathway, regardless of what the model returned.',
           'pathway = (result.confirmation_pathway or "").strip()',
           'needs_pathway = (',
           '    result.risk_tier in (RiskTier.HIGH, RiskTier.CRITICAL)',
           '    or result.confidence < self._closure_floor)',
           'if needs_pathway and not pathway:',
           '    pathway = ("Please see a licensed clinician in person to confirm "',
           '               "this before acting on it.")',
       ])
c.body("The same floor, written compactly, is Equation 4-2.")
c.equation(2, [
    U("requirePathway  ⟺  ("), V("risk"), U(" ∈ {HIGH, CRITICAL})  ∨  ("),
    V("confidence"), U(" < "), V("θ"), U("),     "), V("θ"), U(" = 0.6"),
], note="where risk is the model's harm-if-wrong tier and confidence its calibrated confidence in "
        "the working diagnosis; when either condition holds a concrete confirmation pathway (a "
        "specific test or in-person care) is mandatory, and the node supplies a safe default if "
        "the model omitted one, so a consequential case is never closed on an assertion alone. The "
        "closure floor θ is 0.6.")

c.h(3, "The Report and the Pending-Approval Gate")
c.body("The final node writes the clinician-facing report, summarizing the presentation, the "
       "differential, the recommended tests, the appraised evidence, any medication-safety "
       "concerns, and the working diagnosis with its confirmation pathway. The model writes only "
       "the prose; the status and timestamps are set by the node, and the report is created in a "
       "pending-approval state, so it carries no clinical authority until a clinician signs it. "
       "The patient-facing summary returned at the end of the milestone is likewise composed "
       "deterministically from the working diagnosis rather than free-generated, so the "
       "safety-critical wording cannot be altered by the model and always states that a clinician "
       "reviews the result. These two deterministic gates — the risk floor and the approval "
       "state — are the implementation of the principle that the consequential decisions are "
       "never left to the language model alone.")

# 4.10 Treatment path
c.h(2, "The Treatment Path")
c.body("The treatment path provides management guidance for an already-known condition, as "
       "opposed to working out what is wrong. It is an ordinary peer, with the same one-call shape "
       "as the diagnosis loop, and it was added without modifying any existing component — the "
       "first demonstration in the implementation of the additive extensibility claimed in "
       "Chapter 3.")

c.h(3, "Resolving the Condition and the Single Structured Call")
c.body("The path first resolves the condition to manage, preferring a converged working diagnosis "
       "already on the blackboard and otherwise letting the model read it from the patient's "
       "message. It then makes one structured call that returns general management guidance, "
       "medication options each with its purpose and caution, and red-flags for when to seek "
       "urgent care, all conditioned on the patient's record. If the patient is in fact describing "
       "new symptoms rather than managing a known condition, the model flags it and the path hands "
       "control back to the router with a switch to the diagnosis route — the path never reaches "
       "into the diagnosis path; it simply requests the transition.")

c.h(3, "The Deterministic Medication-Safety Overlay")
c.body("The clinically important part of the path is what happens after the model returns. Rather "
       "than trust the model to have caught a conflict, a deterministic overlay cross-checks every "
       "proposed medication against the patient's recorded allergies and active medications, "
       "flagging an allergy match or a possible duplication, as shown in Listing 4-13. The "
       "patient-facing reply is then composed deterministically from the parts, so the "
       "safety-critical wording cannot be altered by the model, and it always closes by framing "
       "the guidance as general information that a clinician must confirm; the path never "
       "prescribes. Its limitation is stated honestly in the code itself: the overlay is a "
       "conservative substring cross-check against the record, not a curated drug-interaction "
       "database, and it always defers to a clinician.")
c.code(13, "The treatment path's deterministic medication-safety overlay (excerpt).",
       [
           'def _safety_flags(self, result, state) -> list[str]:',
           '    allergens = [a.substance.lower() for a in state.patient.allergies]',
           '    active = [m.name.lower() for m in state.patient.active_medications]',
           '    flags = []',
           '    for med in result.medication_options:',
           '        name = med.name.strip().lower()',
           '        for allergen in allergens:',
           '            if allergen in name or name in allergen:',
           '                flags.append(f"{med.name}: allergy to {allergen} — do not take.")',
           '        for current in active:',
           '            if current in name or name in current:',
           '                flags.append(f"{med.name}: already takes {current} — check "',
           '                             "for duplication or interaction.")',
           '    return flags',
       ])
c.body("Equation 4-3 states the same cross-check as set membership.")
c.equation(3, [
    U("flag("), V("m"), U(")  ⟺  (∃ "), V("a"), U(" ∈ "), V("A"), U(" : "), V("a"),
    U(" ⊑ name("), V("m"), U(") ∨ name("), V("m"), U(") ⊑ "), V("a"), U(")  ∨  (∃ "),
    V("c"), U(" ∈ "), V("M"), U(" : "), V("c"), U(" ⊑ name("), V("m"), U(") ∨ name("),
    V("m"), U(") ⊑ "), V("c"), U(")"),
], note="where m is a proposed medication, A the patient's recorded allergen substances, M their "
        "active medications, and x ⊑ y means the normalised string x is contained in y; a match "
        "against A is flagged as an allergy conflict and a match against M as a possible "
        "duplication. As the code states, this is a conservative substring cross-check against the "
        "record, not a curated interaction database, and it always defers to a clinician.")

# 4.11 Laboratory-review path
c.h(2, "The Laboratory-Review Path")
c.body("The laboratory-review path closes the diagnostic loop with objective data, and it is the "
       "clearest example in the system of keeping the language model out of the clinical "
       "judgement: the model is used only to read messy text, never to interpret it. Like the "
       "treatment path it was added as an ordinary peer, reusing the existing test-review route, "
       "and it required only one additive field on the visit, the laboratory-results dictionary "
       "of Section 4.4.")

c.h(3, "Deterministic Value Parsing")
c.body("The path first parses laboratory values from the patient's message with a deterministic "
       "parser. Only when that finds nothing does it fall back to a single model call as an "
       "extractor for free text — and even then the model's output is re-validated through the "
       "same deterministic parser, so the model can never bypass the reference or inject a value "
       "the parser would not accept. When no values are present at all, the path recommends the "
       "laboratory tests that would best discriminate the current differential and asks the "
       "patient to report them.")

c.h(3, "The Deterministic Clinical Reference")
c.body("The clinical knowledge behind the path is a small, hand-curated, reviewable reference with "
       "no model involvement: a table of aliases mapping the many ways a laboratory is written to "
       "one canonical name, a table of adult reference ranges that turns a raw value into low, "
       "normal, or high, and a table mapping each covered condition to the laboratory pattern that "
       "supports it. Table 4-3 shows a representative sample of the reference ranges. Adding a "
       "condition is a single row, and because a pattern only ever applies to its own condition, "
       "expanding the table cannot create spurious matches elsewhere; conditions the reference "
       "does not cover are simply left untouched, which keeps the path safe in an open world.")
c.table(3, "A representative sample of the deterministic laboratory reference ranges.",
        ["Laboratory", "Reference range", "Below / above the range indicates"],
        [
            ["Haemoglobin (Hb)", "12.0–17.0 g/dL", "low: anaemia"],
            ["MCV", "80–100 fL", "low: microcytosis; high: macrocytosis"],
            ["Ferritin", "30–300 ng/mL", "low: iron deficiency"],
            ["HbA1c", "4.0–5.7 %", "high: hyperglycaemia / diabetes"],
            ["TSH", "0.4–4.0 mIU/L", "high: hypothyroidism; low: hyperthyroidism"],
            ["Creatinine", "0.6–1.3 mg/dL", "high: impaired renal function"],
        ],
        [4.4, 4.2, 6.0],
        body_size=9, hdr_size=9, center_data_from=99)

c.h(3, "Re-Ranking the Differential from Objective Data")
c.body("When values are present, the path stores them on the visit, interprets them "
       "deterministically against the reference, and nudges each covered hypothesis up or down "
       "before re-ranking the differential and updating the working diagnosis in place, as shown "
       "in Listing 4-14. Two details reflect clinical care. A contradiction weighs twice as much as "
       "a match, because a laboratory that should be one way but is the other is stronger evidence "
       "against a hypothesis than a frequently non-specific match is for it. And the confidences "
       "are clamped away from zero and one, so a single laboratory can move the ranking but never "
       "drive a hypothesis to false certainty. The explanation returned to the patient is, again, "
       "composed deterministically and framed as information for a clinician to review.")
c.code(14, "Deterministic interpretation and confidence nudging in lab review (excerpt).",
       [
           'classified, per_condition = interpret(labs, conditions)   # vs the reference',
           'for h in differential:',
           '    info = per_condition.get(h.condition, {})',
           '    if info.get("matched_kb"):',
           '        # net support: matches minus TWICE the contradictions',
           '        support = len(info["matches"]) - 2 * len(info["contradictions"])',
           '        new_conf = self._clamp(h.confidence + self._step * support)',
           '        updated.append(h.model_copy(update={"confidence": round(new_conf, 4)}))',
           '    else:',
           '        updated.append(h)            # not covered -> left untouched',
           'updated.sort(key=lambda h: h.confidence, reverse=True)   # re-rank',
       ])

# 4.12 Concierge
c.h(2, "The Concierge")
c.body("The Concierge owns the entire patient conversation and is the only persona the patient "
       "ever addresses; the reasoning engine of the previous sections is something the Concierge "
       "consults, never something the patient reaches. It is implemented in its own package and, "
       "like every other capability, was added without changing the engine it sits above. This "
       "section describes how it accumulates understanding, how it consults the engine, and how "
       "the decision to stop interviewing is shared between the two.")

c.h(3, "The Accumulated Clinical Picture")
c.body("Across the conversation the Concierge maintains one structured clinical picture, growing "
       "it turn by turn rather than re-deriving it. On each clinical turn it extracts the new "
       "information from the patient's message — in Arabic or English — into a transient "
       "extraction object and merges that into the running picture. Because the picture is "
       "structured, the Concierge can ask its own completeness questions of it directly, "
       "independently of the engine, which is half of the shared sufficiency decision described "
       "below. Non-clinical and small-talk turns are recognized during extraction and answered by "
       "the Concierge itself; they never reach the engine.")

c.h(3, "Consulting the Engine Through the Reasoning Facade")
c.body("The Concierge consults the engine through a conversation-free facade. The decisive "
       "implementation choice here is single-source reuse: the facade does not contain a second "
       "diagnostic prompt or any new medical logic. It reuses the very same reasoning call and "
       "system prompt as the diagnosis path, so the differential, the suggested question, and the "
       "sufficiency judgement all come from one reasoning source rather than a duplicated one that "
       "could drift, as Listing 4-15 shows. The facade also exposes the existing milestone and a "
       "prescription step, again as pure wiring over capabilities that already exist.")
c.code(15, "The Concierge's facade reuses the diagnosis path's own prompt and reasoning call.",
       [
           '# Single-source reuse: the SAME prompt + reasoning call the DiagnosisPath uses.',
           'from app.paths.diagnosis.path import _SYSTEM_PROMPT as DIAGNOSIS_SYSTEM_PROMPT',
           'from app.paths.diagnosis.reasoning import reason_over_context',
           '',
           'class ReasoningFacade:',
           '    async def assess(self, picture: ClinicalPicture) -> AssessResult:',
           '        result = await reason_over_context(',
           '            self._gateway, system_prompt=DIAGNOSIS_SYSTEM_PROMPT,',
           '            context=_render_picture(picture), model=self._model)',
           '        confidence = max((h.confidence for h in result.hypotheses), default=0.0)',
           '        return AssessResult(hypotheses=result.hypotheses,',
           '            suggested_question=result.next_question or "",',
           '            sufficient=result.sufficient, confidence=confidence)',
       ])

c.h(3, "The Shared Sufficiency Decision")
c.body("Deciding when to stop interviewing is split between the two parties, and neither can end "
       "the interview alone. The engine contributes a medical judgement — that it is sufficiently "
       "confident — and the Concierge contributes a completeness judgement — that no critical "
       "field, such as the duration or severity of the complaint, is still missing from the "
       "picture. Only when both hold does the Concierge request the final assessment and present "
       "the result; otherwise it composes the next question, drawing on the engine's suggestion "
       "but phrasing it itself in the patient's language. This conjunction, shown in Listing 4-16, "
       "is the concrete realization of the separation of authority from Chapter 3: the engine "
       "owns medical confidence, the Concierge owns information completeness.")
c.code(16, "The shared sufficiency decision in the Concierge's per-turn loop (excerpt).",
       [
           'assess = await self._facade.assess(self._picture)',
           'cds_enough = assess.sufficient and assess.confidence >= self._facade.confidence_floor',
           'missing = self._missing_fields()          # the Concierge\'s own completeness check',
           'if cds_enough and not missing:            # SHARED sufficiency: both must agree',
           '    self._complete = True',
           '    return self._record(await self._present_result())',
           'return self._record(await self._compose_question(assess.suggested_question, missing))',
       ])

c.h(3, "Presentation, Meta-Turns, and Identity")
c.body("When both halves agree, the Concierge runs the existing milestone through the facade and "
       "presents the working diagnosis, translated into the patient's language and framed as a "
       "possibility to confirm with a clinician; it never invents a diagnosis of its own, only "
       "relays the engine's. The patient-facing reply is generated with the running conversation "
       "as context so the Concierge remembers what has been said and does not re-greet or "
       "re-ask. Identity is handled by the Concierge as well: on the web channel it parses the "
       "patient's name into a lightweight registry, while on the robot a known patient is seeded "
       "before the interview begins through a public preload seam, so the Concierge does not "
       "re-ask what the record already holds. A matching snapshot seam exposes the whole "
       "conversation read-only for persistence, so neither the robot nor the website reaches into "
       "the agent's private state to save a visit.")

c.h(3, "Prescription and the Doctor-Approval Path")
c.body("Once a working diagnosis exists, the facade can propose initial medications, each created "
       "in the pending-approval state of Section 4.4 and carrying no authority until a clinician "
       "signs it. As with the treatment path, a deterministic allergy cross-check runs over the "
       "model's proposals, but here it flags rather than removes — it prepends a visible warning "
       "to any item that matches a recorded allergy and leaves the decision to the doctor. The "
       "patient is told only that a preliminary suggestion awaits review, so the conversation is "
       "never blocked waiting for approval; the doctor independently approves, edits, or rejects "
       "each diagnosis and prescription through the interface of Section 4.14.")

# 4.13 Persistence
c.h(2, "Persistence")
c.body("Persistence stores and reconstructs the blackboard over a single SQLite database accessed "
       "through the asynchronous aiosqlite driver. It is organized into three layers that mirror "
       "the discipline of the rest of the system: a database class that owns the connection and "
       "knows nothing of the domain, three repositories that map each tier to a table, and a thin "
       "facade that composes them into the one load-and-save the orchestrator performs each turn.")

c.h(3, "The Database Class")
c.body("A dedicated database class owns the single connection and does only four things: it opens "
       "and closes the connection, applies the pragmas the system depends on, creates the schema "
       "if it does not exist, and provides a transaction boundary so that multi-row writes are "
       "atomic. It deliberately knows nothing about the domain models — mapping models to rows "
       "belongs to the repositories — which keeps the dependency one-directional. Two pragmas are "
       "applied per connection: write-ahead logging for better read/write concurrency, and "
       "foreign-key enforcement so the session-to-visit-to-patient references cannot be violated. "
       "Listing 4-17 shows the connection setup and the schema.")
c.code(17, "The database class: per-connection pragmas and the idempotent schema (excerpt).",
       [
           'async def connect(self) -> None:',
           '    self._conn = await aiosqlite.connect(self._path)',
           '    self._conn.row_factory = aiosqlite.Row',
           '    await self._conn.execute("PRAGMA journal_mode=WAL")   # read/write concurrency',
           '    await self._conn.execute("PRAGMA foreign_keys=ON")    # referential integrity',
           '    await self._conn.executescript(_SCHEMA_SQL)           # CREATE TABLE IF NOT EXISTS',
           '    await self._conn.commit()',
           '',
           '# _SCHEMA_SQL: one row per tier, the model stored as a JSON document plus a few',
           '# extracted columns (foreign keys + timestamps) used only for lookup and ordering:',
           '#   patients(patient_id PK, data JSON, saved_at)',
           '#   visits  (visit_id PK, patient_id FK, started_at, saved_at, data JSON)',
           '#   sessions(session_id PK, visit_id FK, patient_id FK, started_at, saved_at, data)',
       ])

c.h(3, "The Repositories and JSON-Document Storage")
c.body("Each of the three tiers has its own repository that maps its Pydantic model to and from a "
       "table. The storage strategy is deliberate: each tier is stored as a single row holding the "
       "losslessly serialized model as a JSON document, plus a few extracted columns — the foreign "
       "keys and a timestamp — used only for lookup and ordering. The nested structures are not "
       "normalized into separate tables, because the access patterns are key-based, the documents "
       "are deeply nested and still evolving, and the models already round-trip through JSON "
       "without loss. This is the same property that makes the additive, migration-free extension "
       "of Section 4.4 possible: a new field appears in the JSON document with no schema change. "
       "Each write is an idempotent upsert, so re-saving an unchanged tier every turn is harmless.")

c.h(3, "The Store Facade and Atomic Saves")
c.body("A thin facade composes the three repositories into the load-and-save the orchestrator "
       "needs, putting the correct foreign-key ordering — parents before children — in exactly one "
       "place. Its save runs the three writes inside a single transaction, so a turn is persisted "
       "all-or-nothing: the transcript message, the differential it drove, and the advanced phase "
       "form one logical update, and a half-saved turn would break the audit chain between what "
       "was said and what was concluded. The repositories remain individually accessible for the "
       "callers that touch only one tier, such as the doctor-approval path, which reads and writes "
       "visits alone.")

# 4.14 API layer
c.h(2, "The Application Programming Interface")
c.body("The system is exposed over HTTP by a small FastAPI application. The interface layer is "
       "deliberately thin: it translates HTTP requests into calls on the orchestration service "
       "and contains no clinical logic of its own, so that the same routes can run against the "
       "real, model-backed service or, in tests, against a fake service over an in-memory "
       "database.")

c.h(3, "The Composition Root")
c.body("The application module is the composition root introduced in Section 4.3 — the one place "
       "that constructs the concrete gateway and assembles the object graph. It builds the gateway "
       "from the configured provider, creates the store, the safety guard, and the router, and "
       "registers each clinical path with a single line, which is the entire point of the router: "
       "adding a capability to the running system is one registration, not a change to any "
       "existing component. It manages one shared database connection across the application "
       "lifetime through the framework's startup and shutdown lifecycle. Listing 4-18 shows the "
       "assembly, and it doubles as a concise summary of how the whole system fits together.")
c.code(18, "The composition root: the one place the concrete graph is wired (excerpt).",
       [
           'def build_service(db: Database) -> ConsultationService:',
           '    gateway = make_gateway()                  # provider chosen from settings',
           '    store = ConsultationStore(db)',
           '    guard = SafetyGuard(gateway)',
           '    router_ = Router(LLMClassifier(gateway))',
           '    milestone = Milestone(gateway, retrievers=[PubMedRetriever()])',
           '    router_.register(DiagnosisPath(gateway, milestone=milestone))',
           '    router_.register(TreatmentPath(gateway))   # each capability:',
           '    router_.register(LabReviewPath(gateway))   # one register() line',
           '    return ConsultationService(store=store, guard=guard, router=router_)',
       ])

c.h(3, "The Consultation Endpoints and Streaming")
c.body("Three endpoints serve a consultation: one to start it, one to process a turn and return "
       "the reply as a JSON response, and one to process a turn and stream the outcome as "
       "server-sent events. The streaming endpoint opens the connection immediately and emits a "
       "sequence of discrete events — start, an optional safety event when a turn is escalated, "
       "the phase, the message, and done — so the client is kept informed as the turn progresses. "
       "It is worth being precise about what is streamed: because the per-turn reply is produced "
       "by a structured call that returns a complete JSON object, the system streams progress "
       "events rather than token-by-token text, which is an honest consequence of the structured "
       "interview design rather than a limitation hidden behind a typing animation. The flow of "
       "one streamed turn — guard, then router, then path, then the atomic persistence of the "
       "three tiers — is shown in Figure 4-4.")
c.figure("fig4_2_sequence.png", 4, "Sequence of one streamed consultation turn.", width_cm=14.5)

c.h(3, "The Patient and Doctor Web Channels")
c.body("Two further route groups support the web interfaces that Chapter 5 and the deployment "
       "rely on. A patient channel runs a remote Concierge over the same agent the robot uses, "
       "with registration and login, so a patient can hold the same bilingual consultation from a "
       "browser. A doctor channel exposes the asynchronous approval workflow: it lists visits and "
       "patients, and lets a clinician approve, edit, or reject each diagnosis and each "
       "prescription independently. Both channels persist through the same store as the "
       "consultation endpoints, so a visit conducted by the robot and a visit conducted on the "
       "website are stored identically and are reviewed through the same doctor console. The "
       "composition root tolerates a missing model provider by leaving the patient channel "
       "disabled rather than failing to start, which is what keeps the offline test suite and a "
       "provider-less deployment working.")

# 4.15 Safety layer
c.h(2, "The Safety Layer")
c.body("The system includes a safety layer — a red-flag and emergency check designed to run on "
       "every patient turn, before the router — that is fully implemented and is documented here "
       "as the deployment safety boundary. Its status at runtime is stated plainly at the end of "
       "the section: in the conversation owned by the Concierge, which is the runtime exercised in "
       "this thesis, the layer is deliberately not invoked, per the project's policy. It is "
       "described because it is part of the implemented architecture, not because it is active in "
       "the evaluated path.")

c.h(3, "Defense in Depth: Rules and Model")
c.body("The guard combines two layers. A deterministic rule layer gives an instant, offline, "
       "high-recall screen, and a model assessment judges the nuance the rules cannot — negation, "
       "history, hypotheticals — and weighs the patient's age and comorbidities. The final triage "
       "is the more cautious of the two: the deterministic layer is a floor the model can raise "
       "but never lower. This is a deliberate defense-in-depth arrangement, so that a confident "
       "but wrong model can escalate a missed red flag but can never talk the system down from one "
       "the rules already caught.")

c.h(3, "Never Failing Open")
c.body("The guard's defining property is that it never fails open. If the model call fails or "
       "returns something unparseable, the guard falls back to the deterministic result rather "
       "than crashing or silently downgrading the triage, because a safety check must keep "
       "protecting the patient precisely when the model is unavailable — which is the reason the "
       "deterministic layer exists at all. The check is also pure: it does not mutate state but "
       "returns a result that the caller decides how to act on, which keeps it simple to test and "
       "reason about.")

c.h(3, "Status at Runtime")
c.body("In keeping with the project's policy, the safety layer is disabled in the Concierge "
       "runtime: the Concierge, which owns the patient conversation in both the robot and the "
       "website, does not call the guard, and the reasoning facade does not invoke it either. The "
       "layer is therefore presented honestly as a documented, implemented boundary rather than an "
       "active control in the evaluated system. Activating it in the Concierge runtime, together "
       "with a runtime emergency-escalation policy, is identified as deployment and future work "
       "rather than something exercised in the experiments of Chapter 6.")

# 4.16 Configuration
c.h(2, "Configuration")
c.body("All environment-driven configuration is collected in a single settings module, and "
       "component code reads these constants rather than the environment directly, so behaviour "
       "such as the active provider, the concrete model behind each tier, the call timeout and "
       "retry count, the per-node milestone timeout, and the database path can all be changed in "
       "one place. Centralizing configuration is the counterpart to the dependency-inversion "
       "discipline: just as no component constructs its own gateway, none reads its own "
       "environment.")
c.body("One detail of the settings module is load-bearing for the testing strategy. The module is "
       "written so that importing it — and therefore importing the gateway package — is safe even "
       "when no model-provider key is set: the key is read with an empty default, and it is "
       "validated only by the real gateway when it is actually constructed. This is what lets the "
       "test suite import the gateway package and use the fake gateway with no key, no network, "
       "and no cost, and it is also why a provider-less deployment can still start and serve the "
       "parts of the system that do not need a model.")

# 4.17 Testing
c.h(2, "Testing and Verification")
c.body("The whole implementation is shaped so that it can be verified offline, and this section "
       "describes how, and is honest about what such verification does and does not establish.")

c.h(3, "The Fake Gateway and Scripted Multi-Turn Tests")
c.body("Because every component depends on the gateway interface rather than on a concrete "
       "provider, the entire clinical logic can be exercised with the fake gateway, which returns "
       "scripted responses and records every call it receives. Single calls are tested by "
       "scripting one response; multi-turn flows such as the interview loop are tested by "
       "scripting a distinct structured response per turn and asserting on the state the flow "
       "leaves behind, as illustrated in Listing 4-19. No test requires a network connection, a "
       "model-provider key, or any cost, which is what makes the suite fast, deterministic, and "
       "repeatable on any machine.")
c.code(19, "Offline, deterministic testing of a multi-turn flow with the fake gateway.",
       [
           'gw = FakeGateway(structured=[turn1, turn2],   # scripted per-turn JSON',
           '                 text="Tell me more about the headache.")',
           'agent = ConciergeAgent(facade=facade, gateway=gw, identity=registry)',
           '',
           'await agent.respond("I have a headache")',
           'assert agent._picture.chief_complaint == "headache"   # no network, no key',
       ])

c.h(3, "Coverage by Component")
c.body("The suite covers each component individually, as summarized in Table 4-4. The infrastructure "
       "is tested for its mechanical guarantees — the executor's parallelism, graph validation, "
       "timeouts, and partial-failure behaviour; the gateway's typed completion and error "
       "wrapping; the blackboard's validation and round-tripping — while the clinical components "
       "are tested for their decisions: the sufficiency gate, the deterministic risk floor, the "
       "medication-safety overlay, the laboratory interpretation, and the shared sufficiency of "
       "the Concierge.")
c.table(4, "Offline test coverage by component.",
        ["Component", "What the offline tests verify"],
        [
            ["Blackboard state", "Model validation, defaults, and JSON round-tripping"],
            ["Executor", "Parallelism, graph validation, timeout, and partial failure"],
            ["Model gateway", "Typed completion, error wrapping, and provider behaviour"],
            ["Safety layer", "Deterministic rules and the more-cautious combined triage"],
            ["Router and classifier", "Peer dispatch and the stay / switch / suspend transitions"],
            ["Diagnosis and milestone", "Interview loop, sufficiency gate, and the evidence DAG"],
            ["Treatment and lab-review", "Deterministic safety overlay and lab interpretation"],
            ["Concierge", "Shared sufficiency, picture merging, and meta-turn gating"],
            ["Persistence and API", "Load / save round-trips and the HTTP and streaming endpoints"],
        ],
        [5.0, 10.0],
        body_size=10, hdr_size=10, center_data_from=99)

c.h(3, "What Offline Testing Does and Does Not Establish")
c.body("It is worth being precise about the claim this testing supports. The offline suite "
       "verifies the system's logic and wiring — that the sufficiency gate gates, the risk floor "
       "floors, the executor schedules and degrades as specified, the medication and laboratory "
       "logic behaves deterministically, and the blackboard round-trips through persistence. It "
       "does not, and is not intended to, measure the medical accuracy of the model's outputs; "
       "that is a separate, quantitative question answered on a public benchmark in Chapter 6. "
       "The two forms of verification are complementary: this chapter establishes that the system "
       "behaves as designed, and the next establishes how accurately it diagnoses. The on-device "
       "behaviour of the robot platform is a third, distinct question, addressed as future work "
       "in Chapter 7.")

# 4.18 Summary
c.h(2, "Summary")
c.body("This chapter described the implementation of the system as working software: an "
       "asynchronous Python codebase, built from scratch and organized into layered packages, in "
       "which every component depends on an abstraction rather than a concrete provider. It "
       "covered the Pydantic blackboard with its lifetime tiers and validated value objects; the "
       "domain-agnostic parallel executor; the provider-agnostic gateway with its hosted, local, "
       "and fake implementations; the router and the peer-path contract that lets capabilities "
       "coordinate without calling one another; the diagnosis path with its one-call interview "
       "loop, deterministic sufficiency gate, and evidence milestone; the treatment and "
       "laboratory-review paths with their deterministic safety logic; the Concierge that owns "
       "the conversation through a shared sufficiency decision; the SQLite persistence layer; the "
       "interface with its composition root, streaming endpoints, and patient and doctor "
       "channels; the documented safety layer; and the configuration and testing strategy. Three "
       "principles recurred throughout: dependence on interfaces rather than concrete providers, "
       "deterministic handling of the safety-critical decisions, and additive extension of "
       "existing components. The resulting system is fully testable offline, which underpins the "
       "controlled evaluation reported in the following chapter.")

c.save(OUT)
print("wrote", OUT)
