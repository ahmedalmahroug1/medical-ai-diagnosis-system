# Chapter 1 — Introduction

> Draft v2 · English · passive voice · IEEE citations as `[#]` placeholders (to be mapped to
> the reference list). Updated with the medical-robot framing and the concierge layer.

## 1.1 Overview

Clinical decision-making under uncertainty is one of the most cognitively demanding tasks in
medicine. A clinician must take a history, form a differential diagnosis, weigh competing
hypotheses against evidence, decide which investigations are warranted, and arrive at a working
diagnosis — while remaining accountable for the harm an incorrect conclusion may cause. Clinical
Decision Support Systems (CDSSs) have long been proposed to assist this process [#], but
classical rule-based and ontology-driven systems struggle to scale to the breadth and ambiguity
of real presentations, and cannot converse with a patient in natural language [#].

The recent generation of Large Language Models (LLMs) has changed what is feasible: a model
trained on broad corpora can conduct a fluent clinical interview, reason over symptoms, and
produce a ranked differential without hand-authored rules. This capability also introduces new
engineering problems — an LLM is non-deterministic, can be over-confident, and may hallucinate —
so turning a capable language model into a *trustworthy, extensible, and evaluable* clinical
assistant is a systems problem, not merely a prompting one.

This thesis presents the design, implementation, and evaluation of the **software "brain" of a
small bilingual (Arabic/English) medical-assistant robot**. The brain has two cooperating parts:

- a **Concierge** — an LLM agent that OWNS the entire patient conversation and is the only
  persona the patient sees. It identifies the patient, conducts the interview naturally in the
  patient's language, decides what information matters, and presents results; and
- a **CDSS reasoning engine** — the patient never addresses it directly. It performs only the
  medical reasoning: the differential diagnosis, suggested questions, recommended tests,
  laboratory interpretation, the working diagnosis, and the clinician report.

The two cooperate through a clear separation of authority — the Concierge owns the conversation
and judges when enough information has been gathered; the engine owns the medical reasoning and
the final working diagnosis. Both rest on a disciplined, *additively extensible* architecture
(a shared blackboard, a parallel task graph, a provider-agnostic model gateway, and independent
peer "paths" for different clinical intents), so new capabilities are added without redesigning
existing ones.

The robot platform that the brain drives is a small assistant equipped with a camera, a
microphone and speaker, six servo motors, two wheels, and a Raspberry Pi 5 controller (a laptop
may stand in as the compute during demonstrations). Its embodiment — vision-based patient
recognition, voice input/output, and expressive motion — is delivered in stages on top of the
conversational brain, which is the focus of this thesis.

## 1.2 Motivation

Four observations motivate this work.

**Access to clinical reasoning is unevenly distributed.** In many settings a patient's first
point of contact is delayed, remote, or absent. A robot that can conduct a structured, bilingual
preliminary assessment — and clearly defer to a licensed clinician — has value as a triage and
decision-support aid, not a replacement for medical judgement.

**The interaction, not only the reasoning, decides usefulness.** A clinical engine is only as
good as the history it is given. Measurements in this work show that the same engine reasoning
over a complete account is far more accurate than the same engine left to interview the patient
itself — which is precisely why a dedicated, natural-language Concierge that gathers a mature
history is made the owner of the conversation.

**Architecture decides trustworthiness and growth.** A single large prompt can produce a
plausible diagnosis, but it cannot by itself keep the patient-facing persona separate from the
medical reasoning, nor allow the same reasoning core to be reused across diagnosis, treatment,
and test-review without entanglement. These are properties of a *system*.

**Honest measurement is rare and necessary.** Rather than a single favourable figure, the
reasoning engine is evaluated on a public benchmark (DDXPlus [#]) under controlled
configurations and against an external commercial baseline and published results, so each
component's contribution can be attributed rather than assumed.

## 1.3 Problem Statement

> *How can a capable but non-deterministic LLM be embedded in the software brain of a
> medical-assistant robot such that (i) an LLM Concierge owns a natural, bilingual conversation
> while a separate CDSS engine owns the medical reasoning, (ii) the architecture is extensible
> to new clinical capabilities without redesign, and (iii) the reasoning is rigorously evaluable
> on a public benchmark — keeping the reasoning faithful and the system honest about its limits?*

This decomposes into:

1. **Separation of conversation and reasoning.** How can the patient-facing dialogue be owned by
   one agent while the medical reasoning is owned by another, cooperating through a clean
   interface and a shared, explicit interview-sufficiency decision?
2. **Coordination.** How should the reasoning components share state and run concurrently without
   calling one another directly, so the system stays testable and free of hidden dependencies?
3. **Extensibility.** How can new clinical capabilities (treatment guidance, laboratory-result
   review, knowledge-based re-ranking, and the Concierge itself) be added as independent units
   that reuse the reasoning core without modifying it?
4. **Evaluation.** How can the engine — and the individual contribution of components such as
   retrieval and knowledge-based re-ranking — be measured on a controlled benchmark?

## 1.4 Aim and Objectives

**Aim.** To design, implement, and evaluate the conversational software brain of a bilingual
medical-assistant robot: an LLM Concierge that owns the patient conversation above a CDSS
reasoning engine, on an extensible architecture, validated on a public benchmark.

**Objectives.**

1. Design a layered architecture — blackboard state, a parallel task-graph executor, a
   provider-agnostic gateway, a router with a peer-path contract, and a documented safety layer —
   that isolates concerns and permits offline, deterministic testing.
2. Implement the CDSS reasoning engine: a differential, suggested questions, recommended tests,
   medication-safety checks, evidence retrieval, a working diagnosis, and a clinician report.
3. Implement the **Concierge** as the conversation owner: bilingual interviewing, structured
   history extraction, a shared interview-sufficiency decision with the engine, and natural
   presentation of the engine's results — the patient sees only the Concierge.
4. Demonstrate additive extensibility by adding independent capabilities (a treatment path, a
   laboratory-review path, and a knowledge-based re-ranking layer) without changing existing
   components.
5. Evaluate the reasoning engine on DDXPlus under controlled configurations and against an
   external baseline and published work, reporting top-k accuracy and attributing each
   component's effect.
6. Define the staged path that integrates the brain with the robot platform (vision-based
   recognition, voice, and embodiment).

## 1.5 Scope and Delimitations

This thesis concerns the **conversational software brain** of the robot.

- **In scope:** the Concierge (conversation owner); the CDSS reasoning engine (diagnosis,
  treatment, laboratory-review); the coordination, gateway, and persistence layers; and a
  benchmark-based evaluation of the reasoning.
- **Staged / adjacent:** the robot embodiment — camera-based patient recognition, voice
  (speech-to-text and text-to-speech), and motion (servos and wheels) — is built in stages on
  top of the brain; this thesis specifies its interfaces and first stage and reports the rest as
  ongoing work.
- **Delimitations:** the reasoning is evaluated in English on a public benchmark with a simulated
  patient; the system is positioned as decision *support* that defers final authority to a
  licensed clinician and does not prescribe. A red-flag safety layer is part of the architecture
  and is documented as the deployment safety boundary; runtime emergency-escalation policy is
  treated as deployment work rather than exercised in the experiments. A clinical trial with real
  patients is out of scope.

## 1.6 Contributions

1. **A Concierge-as-conversation-owner architecture.** An LLM agent owns a natural, bilingual
   patient conversation and consults a separate CDSS reasoning engine; the patient never
   addresses the engine, and interview sufficiency is a *shared* decision (the engine judges
   medical confidence; the Concierge judges information completeness). This directly addresses
   the interaction bottleneck identified by measurement.

2. **An extensible, peer-path CDSS.** A blackboard-coordinated design in which clinical
   capabilities are independent units. Extensibility is demonstrated, not merely claimed: a
   treatment path, a laboratory-review path, a knowledge-based re-ranking layer, and the
   Concierge itself were all added without modifying existing components.

3. **A controlled, attributable evaluation.** The reasoning engine is measured on DDXPlus across
   open-book and interview configurations, with and without retrieval, across model strengths,
   and against an external commercial baseline and published results — so each component's effect
   is isolated rather than assumed.

4. **A practical, bilingual, multi-capability assistant** that diagnoses, gives treatment
   guidance with a deterministic medication-safety overlay, and reviews laboratory results
   against a deterministic clinical reference to update the working diagnosis — forming the brain
   of a medical-assistant robot built in stages.

## 1.7 Thesis Organization

**Chapter 2** reviews the background and related work: clinical decision support, LLM-based
diagnosis, conversational/agent architectures, and the benchmark and baselines used for
comparison. **Chapter 3** presents the system design and architecture — the blackboard state
model, the parallel executor, the gateway, the router and peer-path contract, the diagnosis,
treatment, and laboratory-review capabilities, and the Concierge layer that owns the
conversation. **Chapter 4** details the implementation. **Chapter 5** describes the experimental
setup and reports the results on DDXPlus and against the external baseline and published work.
**Chapter 6** discusses the findings and their implications. **Chapter 7** concludes and sets out
the staged integration of the brain with the robot platform (vision, voice, and embodiment).
