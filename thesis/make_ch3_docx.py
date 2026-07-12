# -*- coding: utf-8 -*-
"""
thesis/make_ch3_docx.py
-----------------------
Chapter 3 (System Design and Architecture) -> thesis/Chapter_3_System_Design.docx, Sabratha
standard, headings AUTO-NUMBERED (3.1, 3.1.1, ...). Grounded in the actual codebase
(app/core/state.py, app/execution/executor.py, app/llm/base.py, app/routing/*,
app/paths/diagnosis/milestone.py, app/concierge/*, app/orchestration/service.py).
Run: python thesis/make_ch3_docx.py
"""
from __future__ import annotations
import os
from _thesis_style import ChapterDoc, CHK

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, os.environ.get("CH3_OUT", "Chapter_3_System_Design.docx"))

c = ChapterDoc(3, "SYSTEM DESIGN AND ARCHITECTURE")

# 3.1 Introduction
c.h(2, "Introduction")
c.body("The previous chapter identified a clear research gap: although Large Language Models, "
       "Retrieval-Augmented Generation, medical reasoning, and multi-agent methods each address "
       "part of the medical decision-support problem, few systems integrate them within a single, "
       "extensible, and verifiable architecture, and fewer still separate the patient-facing "
       "conversation from the underlying clinical reasoning. This chapter presents the design of "
       "the proposed system, which addresses that gap.")
c.body("The system is the software brain of a bilingual medical-assistant robot. It is organized "
       "as two cooperating parts: a Concierge that owns the entire patient conversation, and a "
       "Clinical Decision Support System (CDSS) reasoning engine that performs the medical "
       "reasoning. The design is described from the bottom up, beginning with the shared state "
       "that all components coordinate through, then the execution and model-access "
       "infrastructure, the routing and path abstractions, the diagnostic reasoning pipeline, the "
       "additional clinical capabilities, the Concierge layer, and finally the per-turn "
       "orchestration that assembles everything. The chapter focuses on how the components are "
       "structured and why, rather than on implementation detail, which is presented in "
       "Chapter 4.")

# 3.2 Design Goals and Principles
c.h(2, "Design Goals and Principles")
c.body("The architecture is shaped by a small number of principles that recur throughout the "
       "design and explain most of its structural decisions.")
c.lead("Coordination through shared state, not direct calls.",
       "Components never invoke one another directly. They read from, and write their structured "
       "contributions back to, a single shared state object known as the blackboard. This one "
       "rule is what prevents a system of cooperating components from collapsing into the "
       "tangled, hard-to-debug dependencies that the literature identifies as the central failure "
       "mode of multi-component designs.")
c.lead("Separation by lifetime and by concern.",
       "State is divided according to how long each piece of information must live, rather than "
       "according to which feature produced it; and the patient-facing conversation is separated "
       "from the medical reasoning. Both separations allow new capabilities to be added without "
       "disturbing existing ones.")
c.lead("Provider-agnostic and testable.",
       "Every component depends on abstract interfaces (the model gateway, the path contract, the "
       "classifier) rather than on concrete providers. This makes the underlying language model "
       "or database replaceable through configuration, and allows the entire system to be "
       "exercised offline and deterministically against test doubles, with no network access, API "
       "key, or cost.")
c.lead("Additive extensibility.",
       "New clinical capabilities are introduced as independent peer units that reuse the existing "
       "reasoning core, rather than as modifications to it. Extensibility is therefore "
       "demonstrated rather than merely asserted.")
c.lead("Safety by construction.",
       "Safety-critical decisions do not depend on the language model behaving correctly. "
       "Deterministic rules provide a floor that the model can raise but never lower, "
       "safety-critical wording is composed deterministically rather than generated, and a "
       "consequential conclusion is never closed without a concrete confirmation pathway.")

# 3.3 Architecture Overview
c.h(2, "Architecture Overview")
c.body("The system is organized as a stack of layers, shown in Figure 3-1. The patient interacts "
       "only with the Concierge, a bilingual language-model agent that owns the conversation. The "
       "Concierge consults the CDSS reasoning engine through a narrow interface (the "
       "ReasoningFacade) and never exposes it directly. The reasoning engine contains the "
       "orchestration and routing logic, the clinical paths, and the diagnostic evidence "
       "pipeline. All layers rest on three shared services — the model gateway, the parallel task "
       "executor, and the safety layer — and coordinate through a blackboard state that is "
       "persisted to a local database between turns.")
c.figure("fig3_1_layers.png", 1, "Layered architecture of the proposed system.", width_cm=10.0)
c.body("Each layer depends only on the layers below it and on shared abstractions, never on the "
       "layers above. This strict direction of dependency is what keeps the lower layers "
       "(state, execution, model access) free of any knowledge of the clinical or conversational "
       "logic, and is the reason each can be tested in isolation. The remainder of this chapter "
       "describes each layer in turn.")

# 3.4 Blackboard
c.h(2, "The Blackboard State Model")
c.body("At the centre of the architecture is the blackboard: the single shared state that every "
       "component coordinates through. Rather than being divided by feature, the state is divided "
       "into three tiers by lifetime, because lifetime is independent of any particular clinical "
       "path and therefore the same three tiers serve every path without duplication. The three "
       "tiers are summarized in Table 3-1 and illustrated in Figure 3-2.")
c.table(1, "The three blackboard tiers, separated by lifetime.",
        ["Tier", "Lifetime", "Representative contents"],
        [
            ["PatientRecord", "Permanent (all visits)",
             "demographics; chronic conditions; medications; allergies; past diagnoses; visit "
             "history"],
            ["VisitState", "One clinical encounter",
             "chief complaint; differential; recommended tests; lab results; evidence; working "
             "diagnosis; report; resume route"],
            ["SessionState", "One conversation session",
             "transcript; phase; active route; interview-iteration counter; last safety result; "
             "language"],
        ],
        [3.2, 3.6, 8.2], body_size=9.5, hdr_size=9.5, center_data_from=99)
c.figure("fig3_2_blackboard.png", 2, "The three blackboard tiers, bundled per turn as the "
         "ConsultationState.", width_cm=14.0)
c.body("PatientRecord is the patient’s permanent medical memory; it is loaded at the start of "
       "every visit and persisted as it changes, giving the system the ability to remember a "
       "patient across encounters. VisitState holds one clinical encounter and is persisted when "
       "the encounter ends, so a patient can return to it — for example, after obtaining a "
       "laboratory result the system requested. SessionState is the most ephemeral tier and holds "
       "the live transcript, the current diagnostic phase, the active path, and a bounded "
       "interview-iteration counter that prevents the interview loop from continuing "
       "indefinitely. For a single turn, one instance of each tier is bundled into a "
       "ConsultationState, which is the object a component receives, reads from, and writes back "
       "to. The state is validated on every assignment, so an illegal write — such as a "
       "confidence value outside the legal range — fails at the moment of writing rather than "
       "corrupting the state silently. The model contains no business logic and performs no "
       "input or output, which keeps it free of any coupling to the language-model provider or "
       "the database.")

# 3.5 Executor
c.h(2, "The Parallel Task-Graph Executor")
c.body("Several steps of the diagnostic pipeline are independent of one another and can run "
       "concurrently. To exploit this, the system includes a small, domain-agnostic executor that "
       "runs a set of tasks organized as a directed acyclic graph. Each task is an asynchronous "
       "operation together with its dependencies; the executor launches every task whose "
       "dependencies are satisfied as soon as they are satisfied, processes completions as they "
       "arrive, and thereby achieves the maximum safe degree of parallelism.")
c.body("The executor distinguishes two kinds of dependency. A required dependency must succeed "
       "for a dependent task to run; if it does not, the dependent task is skipped, and the skip "
       "cascades to its own dependents. An optional dependency contributes its result if it is "
       "available but never blocks or skips the dependent task. This distinction is what allows "
       "the diagnostic pipeline to degrade gracefully: if one evidence source times out, the "
       "tasks that merely use its result still run without it, while only the genuinely "
       "load-bearing steps can halt the run. Before any task is executed, the graph is validated "
       "for duplicate names, unknown dependencies, and cycles, so a malformed graph fails "
       "immediately and predictably rather than midway through execution. Each task may also bound "
       "its own runtime, and a task that fails or exceeds its timeout does not cancel its "
       "siblings. The executor itself never decides how to interpret a failure; it records the "
       "outcome of every task and returns the report, leaving the clinical interpretation of a "
       "degraded run to the caller. Because the executor knows nothing about hypotheses, evidence, "
       "or the model, it can be tested exhaustively in isolation.")

# 3.6 Gateway
c.h(2, "The Provider-Agnostic Model Gateway")
c.body("Every component that uses a language model does so through a single abstract gateway "
       "interface, never through a concrete provider. The interface exposes three primitives: a "
       "structured-output call that returns a parsed object, a plain-text call, and a streaming "
       "call that yields text incrementally for the patient-facing reply. A convenience method "
       "built on top of the structured call validates the model’s output against a caller-supplied "
       "schema, so that a malformed response becomes a single, clean error in one place rather "
       "than an ad-hoc parsing failure scattered across the system.")
c.body("Each call expresses an intent rather than a model name, by selecting one of two model "
       "tiers: a fast tier for cheap, low-latency turn-taking and extraction, and a reasoning tier "
       "for the most demanding diagnostic and synthesis work. The gateway maps each tier to a "
       "concrete model defined in configuration, so changing the underlying model is a "
       "configuration change that touches no component. A single factory selects the provider "
       "(for example, a cloud provider or a local model), and a fake gateway implements the same "
       "interface for offline testing. Because the gateway returns plain data and knows nothing "
       "about the clinical domain models, it remains pure infrastructure with no coupling to the "
       "reasoning layer.")

# 3.7 Safety layer
c.h(2, "The Safety Layer")
c.body("The system includes a safety layer that performs a red-flag check intended to identify "
       "presentations requiring emergency or urgent care. It combines two assessments in a "
       "defense-in-depth arrangement: a deterministic rule layer that runs instantly and offline, "
       "and a language-model assessment that judges nuance the rules cannot, such as negation, "
       "history, and the influence of age and comorbidities. The final triage is the more "
       "cautious of the two, so the deterministic layer acts as a floor that the model can raise "
       "but never lower. Critically, the check never fails open: if the model call fails or "
       "returns something unparseable, the layer falls back to the deterministic result rather "
       "than crashing or silently downgrading, because a safety check must keep protecting the "
       "patient even when the model is unavailable.")
c.body("The safety layer is retained in the architecture as the documented deployment safety "
       "boundary. In the deployed conversational configuration, however, the Concierge accesses "
       "the reasoning engine directly through the ReasoningFacade rather than through the "
       "guard-protected service path, so the safety layer is present and documented but inactive "
       "at runtime, and runtime emergency-escalation policy is treated as deployment work rather "
       "than exercised in the experiments of this thesis.")

# 3.8 Routing
c.h(2, "Routing and the Peer-Path Contract")
c.body("A clinical path is one self-contained way of handling a patient turn — diagnosis, "
       "treatment, laboratory review, and so on. Every path implements the same contract: it "
       "declares the single route it handles and exposes one method that produces a reply for a "
       "turn while reading from and writing to the blackboard. Crucially, every path is a peer: no "
       "path is privileged as a default, and a path must never import or call another path. To "
       "involve another capability, a path returns a transition request, and a single authority — "
       "the router — performs the change. This is the same discipline the blackboard imposes on "
       "the components, applied at the level of whole paths, and it is what prevents a multi-path "
       "system from degenerating into paths calling paths.")
c.body("A path can request exactly one of three transitions, summarized in Table 3-2. The "
       "deliberately small set of options keeps control flow easy to reason about; the one piece "
       "of cross-path state that must outlive a turn — where to resume after a suspension — is "
       "stored on the VisitState, consistent with the blackboard discipline.")
c.table(2, "The three transition kinds a path can request.",
        ["Transition", "Carries a route", "Effect"],
        [
            ["STAY", "no", "the path that handled the turn keeps the next turn"],
            ["SWITCH", "yes", "hand the conversation to the named route; clear any pending resume"],
            ["SUSPEND", "yes",
             "run the named interim path, then resume the suspending path later"],
        ],
        [3.0, 3.3, 8.7], body_size=10, hdr_size=10, center_data_from=1)
c.body("When the router receives a turn, it first continues an already-active path if one is "
       "registered, then resumes a suspended path if one is waiting, and only otherwise asks a "
       "classifier to decide which path should handle the turn (Figure 3-4). The classifier is a "
       "single fast-tier model call placed behind an interface, so it can be replaced by a "
       "deterministic double in tests. If the classifier fails or names a route with no "
       "registered path, the router returns a short clarifying question rather than dispatching to "
       "an arbitrary path, on the principle that asking is safer than guessing.")
c.figure("fig3_4_router.png", 4, "The router dispatches a turn to one of a registry of peer "
         "paths and applies the transition each path requests.", width_cm=14.0)

# 3.9 Diagnosis path + milestone
c.h(2, "The Diagnosis Path and Evidence Milestone")
c.body("The diagnosis path is the deepest clinical capability, and it has two distinct modes. The "
       "common mode is a cheap interview loop: for the great majority of turns, a single "
       "structured model call performs clinical understanding, updates the running differential, "
       "judges whether enough information has been gathered, and, if not, plans the single most "
       "informative next question. A deterministic sufficiency gate sits on top of the model’s own "
       "judgement: it refuses to converge while confidence is below a defined floor, and it is "
       "bounded by the interview-iteration counter so the loop can never continue indefinitely.")
c.h(3, "The Evidence Milestone")
c.body("When the sufficiency gate is satisfied, the path runs the milestone: a run-once evidence "
       "pipeline that turns the gathered differential into a calibrated, risk-gated working "
       "diagnosis and a draft report. The milestone is expressed as a directed acyclic graph and "
       "handed to the executor, so its independent steps run concurrently (Figure 3-5). Its nodes "
       "and their dependencies are listed in Table 3-3.")
c.table(3, "Nodes of the diagnosis evidence milestone.",
        ["Node", "Depends on", "Role"],
        [
            ["differential", "(interview result)", "consolidated, honestly ranked differential"],
            ["test_rec", "differential", "tests that best discriminate the leading hypotheses"],
            ["med_safety", "differential", "medication check against the patient’s record"],
            ["query_plan", "differential", "one focused literature query per hypothesis"],
            ["evidence:source", "differential (opt. query_plan)", "retrieved candidate papers"],
            ["evidence_appraise", "differential (opt. sources)",
             "per-paper extracted external findings"],
            ["evidence_synthesis", "differential, appraise", "by-hypothesis evidence brief"],
            ["kb_rerank", "differential", "knowledge-base prior re-ranking (optional)"],
            ["working_diagnosis", "differential, synthesis, med_safety (opt. test_rec, kb_rerank)",
             "calibrated, risk-gated conclusion"],
            ["report", "working_diagnosis (opt. med_safety, test_rec)",
             "draft clinician report (pending approval)"],
        ],
        [3.4, 5.2, 6.4], body_size=8.5, hdr_size=8.5, center_data_from=99)
c.figure("fig3_5_milestone.png", 5, "The diagnosis evidence milestone as a parallel DAG.",
         width_cm=12.5)
c.body("Only the differential node is load-bearing: if it fails, the milestone degrades to "
       "advising in-person care rather than guessing. Every other branch is designed to fail "
       "safely. Medication-safety and the literature search depend on the differential and the "
       "patient record, not on test recommendation, so they run in parallel with it. The "
       "retrieval sub-pipeline is itself agentic: a planner turns each leading hypothesis into a "
       "focused query, retrieval runs those queries against one or more sources, an appraisal step "
       "reads each retrieved paper independently and extracts the concrete finding it contributes, "
       "and a synthesis step combines those findings into a per-hypothesis brief. Because the "
       "evidence sources are optional dependencies and the appraisal and synthesis steps return "
       "empty results when there is no evidence, the milestone produces a working diagnosis "
       "whether retrieval succeeds, fails, or is disabled entirely. An optional knowledge-base "
       "re-ranking node can additionally adjust the differential using a curated disease prior.")
c.body("Two deterministic safeguards protect the conclusion. First, the working-diagnosis node "
       "applies a fixed floor on top of the model: if the harm-if-wrong tier is high or "
       "confidence is below the closure floor, a concrete confirmation pathway — a specific test "
       "or in-person care — is mandatory, and the node supplies a safe default if the model omits "
       "it, so a consequential case is never closed by asserting a diagnosis alone. Second, the "
       "patient-facing summary is composed deterministically from the working diagnosis rather "
       "than freely generated, so the safety-critical wording cannot be hallucinated, and the "
       "report is created as pending approval, with no clinical authority until a clinician signs "
       "it.")

# 3.10 Treatment + lab review
c.h(2, "The Treatment and Laboratory-Review Paths")
c.body("Two further clinical paths demonstrate the additive extensibility of the architecture: "
       "each was added as an independent peer that reuses the existing contract, router, and "
       "blackboard, without modifying any existing component.")
c.h(3, "The Treatment Path")
c.body("The treatment path provides management guidance for an already-known condition, as "
       "opposed to working out what is wrong. It first resolves the condition to manage — "
       "preferring a converged working diagnosis already on the blackboard, otherwise reading it "
       "from the patient’s message — and then makes a single structured call that produces general "
       "management guidance, medication options, and warning signs, given the patient’s record. A "
       "deterministic safety overlay then cross-checks every proposed medication against the "
       "patient’s recorded allergies and active medications, never trusting the model to have "
       "caught a conflict, and the patient-facing reply is composed deterministically and framed "
       "as general information for a clinician to confirm.")
c.h(3, "The Laboratory-Review Path")
c.body("The laboratory-review path closes the diagnostic loop with objective data, and its "
       "clinical judgement is deliberately deterministic rather than model-driven. When the "
       "patient has not yet provided values, the path recommends the laboratory tests that would "
       "best discriminate the current differential and asks the patient to report them. When "
       "values are present, it parses them, stores them on the visit, interprets them against a "
       "deterministic clinical reference of expected ranges and disease patterns, nudges the "
       "confidence of each affected hypothesis up or down accordingly, re-ranks the differential, "
       "updates the working diagnosis in place, and explains the result. A language-model call is "
       "used only as a fallback parser for messy free text, never to make the clinical "
       "interpretation.")

# 3.11 Concierge
c.h(2, "The Concierge Layer")
c.body("The Concierge is the outermost layer and the only persona the patient sees. It owns the "
       "entire conversation: it identifies the patient and detects the language, conducts the "
       "interview naturally in Arabic or English, accumulates a structured clinical picture across "
       "turns, handles small talk and meta-questions itself, and presents the final result. It "
       "never invents a diagnosis; all clinical content originates in the reasoning engine and is "
       "only relayed by the Concierge.")
c.body("The Concierge consults the reasoning engine through a narrow facade rather than through "
       "the conversational service, as shown in Figure 3-6. On each clinical turn it merges the "
       "newly extracted information into the running clinical picture and asks the facade to "
       "assess it; the assessment reuses the same single diagnostic reasoning call as the "
       "diagnosis path, returning the differential, the most informative next question, and the "
       "engine’s own sufficiency judgement and confidence. The decision to end the interview is "
       "shared: it is taken only when the engine is sufficiently confident and the Concierge "
       "independently judges that no critical field is still missing. While either condition is "
       "unmet, the Concierge composes the next question itself, free to rephrase or replace the "
       "engine’s suggestion, because it owns the conversation. When both agree, the Concierge "
       "asks the facade to finalize, which runs the existing evidence milestone and returns the "
       "working diagnosis, recommended tests, and report; the Concierge then presents this "
       "outcome in the patient’s language as a possibility to confirm with a clinician.")
c.figure("fig3_6_concierge.png", 6, "The Concierge owns the conversation and consults the CDSS "
         "reasoning engine through the ReasoningFacade, with a shared sufficiency decision.",
         width_cm=14.0)
c.body("This separation gives each part a single, clear authority: the Concierge owns the "
       "conversation and judges information completeness, while the reasoning engine owns the "
       "medical reasoning and the working diagnosis. It also reflects a central design priority: "
       "that a capable, natural-language interviewer should feed the reasoning engine a mature "
       "account rather than leaving the engine to interview the patient itself.")

# 3.12 Orchestration
c.h(2, "Per-Turn Orchestration and Persistence")
c.body("A per-turn orchestrator assembles the lower layers so that no individual client — the web "
       "frontend, the robot, or the test harness — can wire them incorrectly. It is "
       "client-agnostic: every client is simply a caller that starts a consultation and sends "
       "turns, and everything below the orchestrator operates on text as the single source of "
       "truth. The flow it enforces for each turn is shown in Figure 3-3.")
c.figure("fig3_3_orchestration.png", 3, "The per-turn orchestration flow.", width_cm=11.0)
c.body("For each turn the orchestrator loads the blackboard for the session, runs the safety "
       "check first on the current message — before any routing and with the message deliberately "
       "not yet in the transcript — and, if a red flag is raised, bypasses routing entirely and "
       "returns escalation advice. Otherwise it routes the turn to a path, which applies its own "
       "transition internally. The orchestrator alone owns the transcript, appending the patient "
       "message and the reply after the safety and routing steps have run on prior history, and it "
       "finally persists all three tiers together. Persistence is provided by a local database "
       "(SQLite) behind a store interface whose only responsibilities are to load and save state; "
       "creating records and assigning identifiers is orchestration, not persistence. Because the "
       "store reuses an existing patient’s permanent record when one is supplied, a patient’s "
       "history is carried across visits. As noted in Section 3.7, in the deployed conversational "
       "configuration the Concierge drives the reasoning engine through the facade rather than "
       "through this guard-protected service path.")

# 3.13 Summary
c.h(2, "Summary")
c.body("This chapter presented the design of the proposed system as a layered architecture in "
       "which all components coordinate through a single blackboard divided by lifetime, run their "
       "independent work on a domain-agnostic parallel executor, and reach the language model only "
       "through a provider-agnostic gateway. Clinical capabilities are independent peer paths "
       "coordinated by a single router under a three-option transition contract; the diagnosis "
       "path adds a parallel evidence milestone with deterministic safety floors; and the "
       "treatment and laboratory-review paths demonstrate that new capabilities can be added "
       "without modifying existing ones. Above the reasoning engine, the Concierge owns the "
       "bilingual conversation and consults the engine through a narrow facade with a shared "
       "interview-sufficiency decision, while a per-turn orchestrator assembles the layers and "
       "persists state between turns. The following chapter describes how this design was "
       "implemented.")

c.save(OUT)
print("wrote", OUT)
