# -*- coding: utf-8 -*-
"""
thesis/make_ch1_docx.py
-----------------------
Chapter 1 (Introduction) -> thesis/Chapter_1_Introduction.docx, Sabratha standard, headings
AUTO-NUMBERED (1.1, 1.1.1, ...), author-year citations. Converts the v2 introduction draft
(thesis/Chapter_1_Introduction.md). Run: python thesis/make_ch1_docx.py
"""
from __future__ import annotations
import os
from _thesis_style import ChapterDoc

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "Chapter_1_Introduction.docx")

c = ChapterDoc(1, "INTRODUCTION")

# 1.1 Overview
c.h(2, "Overview")
c.body("Clinical decision-making under uncertainty is one of the most cognitively demanding tasks "
       "in medicine. A clinician must take a history, form a differential diagnosis, weigh "
       "competing hypotheses against evidence, decide which investigations are warranted, and "
       "arrive at a working diagnosis, while remaining accountable for the harm an incorrect "
       "conclusion may cause. Clinical Decision Support Systems (CDSSs) have long been proposed to "
       "assist this process, but classical rule-based and ontology-driven systems struggle to "
       "scale to the breadth and ambiguity of real presentations, and cannot converse with a "
       "patient in natural language.")
c.body("The recent generation of Large Language Models (LLMs) has changed what is feasible: a "
       "model trained on broad corpora can conduct a fluent clinical interview, reason over "
       "symptoms, and produce a ranked differential without hand-authored rules. This capability "
       "also introduces new engineering problems, as an LLM is non-deterministic, can be "
       "over-confident, and may hallucinate; turning a capable language model into a trustworthy, "
       "extensible, and evaluable clinical assistant is therefore a systems problem, not merely a "
       "prompting one.")
c.body("This thesis presents the design and implementation of a small bilingual (Arabic and "
       "English) intelligent medical-assistant robot, together with a controlled evaluation of "
       "its clinical reasoning. The robot is a complete system: a physical platform that "
       "recognises the patient, converses by voice, and moves as it speaks, driven by a software "
       "brain that conducts the consultation and performs the medical reasoning. The brain has two "
       "cooperating parts:")
c.bullets([
    ("a Concierge", "an LLM agent that owns the entire patient conversation and is the only "
     "persona the patient sees. It identifies the patient, conducts the interview naturally in "
     "the patient’s language, decides what information matters, and presents results; and"),
    ("a CDSS reasoning engine", "which the patient never addresses directly. It performs only the "
     "medical reasoning: the differential diagnosis, suggested questions, recommended tests, "
     "laboratory interpretation, the working diagnosis, and the clinician report."),
], key="brain")
c.body("The two cooperate through a clear separation of authority: the Concierge owns the "
       "conversation and judges when enough information has been gathered, while the engine owns "
       "the medical reasoning and the final working diagnosis. Both rest on a disciplined, "
       "additively extensible architecture (a shared blackboard, a parallel task graph, a "
       "provider-agnostic model gateway, and independent peer “paths” for different clinical "
       "intents), so new capabilities can be added without redesigning existing ones.")
c.body("The robot platform that the brain drives is a small assistant equipped with a camera, a "
       "microphone and a speaker, and six servo motors driven through an ESP32 microcontroller and "
       "a PCA9685 driver. The robot software is designed to execute on a Raspberry Pi 5 and can "
       "also run on a development laptop during implementation. Its embodiment, comprising "
       "vision-based patient recognition, bilingual voice input and output, and expressive motion, "
       "is fully designed, implemented, and integrated with the brain, and is described in "
       "Chapter 5; the present thesis quantitatively evaluates the clinical reasoning engine, "
       "while the embodiment is delivered as a working, demonstrable platform.")
c.body("Figure 1-1 gives a high-level map of the whole system, from the patient and the robot's "
       "senses, through the Concierge and the retrieval-augmented reasoning engine it consults, to "
       "the asynchronous doctor approval and the saved visit. The chapters that follow expand each "
       "part of this map in turn.")
c.figure("fig1_1_overview.png", 1, "High-level overview of the intelligent medical robot: the "
         "patient and the robot embodiment, the Concierge that owns the bilingual conversation, "
         "the retrieval-augmented CDSS engine it consults, and the asynchronous doctor-approval "
         "and persistence tail.", width_cm=14.5)

# 1.2 Motivation
c.h(2, "Motivation")
c.body("Four observations motivate this work.")
c.lead("Access to clinical reasoning is unevenly distributed.",
       "In many settings a patient’s first point of contact is delayed, remote, or absent. A "
       "robot that can conduct a structured, bilingual preliminary assessment, and clearly defer "
       "to a licensed clinician, has value as a triage and decision-support aid, not a "
       "replacement for medical judgement.")
c.lead("The interaction, not only the reasoning, decides usefulness.",
       "A clinical engine is only as good as the history it is given, so the way that history is "
       "gathered matters as much as the reasoning applied to it. This is why a dedicated, "
       "natural-language Concierge that gathers a mature history is made the owner of the "
       "conversation, above a structured reasoning pipeline; the evaluation in Chapter 6 shows "
       "that this structured system, with retrieval, is more accurate than letting a language "
       "model interview and diagnose unaided.")
c.lead("Architecture decides trustworthiness and growth.",
       "A single large prompt can produce a plausible diagnosis, but it cannot by itself keep the "
       "patient-facing persona separate from the medical reasoning, nor allow the same reasoning "
       "core to be reused across diagnosis, treatment, and test review without entanglement. "
       "These are properties of a system.")
c.lead("Honest measurement is rare and necessary.",
       "Rather than reporting a single favourable figure, the reasoning engine is evaluated on a "
       "public benchmark (DDXPlus (Fansi Tchango et al., 2022)) in interview mode, across three "
       "controlled configurations and two language models of differing capability, so that each "
       "component’s contribution can be attributed rather than assumed.")

# 1.3 Problem Statement
c.h(2, "Problem Statement")
c.quote("How can a capable but non-deterministic LLM be embedded in the software brain of a "
        "medical-assistant robot such that (i) an LLM Concierge owns a natural, bilingual "
        "conversation while a separate CDSS engine owns the medical reasoning, (ii) the "
        "architecture is extensible to new clinical capabilities without redesign, and (iii) the "
        "reasoning is rigorously evaluable on a public benchmark, keeping the reasoning faithful "
        "and the system honest about its limits?")
c.body("This problem decomposes into four questions:")
c.numbered([
    ("Separation of conversation and reasoning.", "How can the patient-facing dialogue be owned "
     "by one agent while the medical reasoning is owned by another, cooperating through a clean "
     "interface and a shared, explicit interview-sufficiency decision?"),
    ("Coordination.", "How should the reasoning components share state and run concurrently "
     "without calling one another directly, so the system stays testable and free of hidden "
     "dependencies?"),
    ("Extensibility.", "How can new clinical capabilities (treatment guidance, laboratory-result "
     "review, knowledge-based re-ranking, and the Concierge itself) be added as independent units "
     "that reuse the reasoning core without modifying it?"),
    ("Evaluation.", "How can the engine, and the individual contribution of components such as "
     "retrieval and knowledge-based re-ranking, be measured on a controlled benchmark?"),
], key="decompose")

# 1.4 Aim and Objectives
c.h(2, "Aim and Objectives")
c.lead("Aim.",
       "To design and implement a complete bilingual intelligent medical-assistant robot, and to "
       "evaluate its clinical reasoning on a public benchmark: an LLM Concierge that owns the "
       "patient conversation above a CDSS reasoning engine, built on an extensible architecture, "
       "and embodied in a physical platform that recognises the patient, speaks bilingually, and "
       "moves.")
p = c.doc.add_paragraph(); p.add_run("Objectives.").bold = True
c.numbered([
    "Design a layered architecture (blackboard state, a parallel task-graph executor, a "
    "provider-agnostic gateway, a router with a peer-path contract, and a documented safety "
    "layer) that isolates concerns and permits offline, deterministic testing.",
    "Implement the CDSS reasoning engine: a differential diagnosis, suggested questions, "
    "recommended tests, medication-safety checks, evidence retrieval, a working diagnosis, and a "
    "clinician report.",
    "Implement the Concierge as the conversation owner: bilingual interviewing, structured "
    "history extraction, a shared interview-sufficiency decision with the engine, and natural "
    "presentation of the engine’s results, so that the patient sees only the Concierge.",
    "Demonstrate additive extensibility by adding independent capabilities (a treatment path, a "
    "laboratory-review path, and a knowledge-based re-ranking layer) without changing existing "
    "components.",
    "Evaluate the reasoning engine on DDXPlus in interview mode, across three controlled "
    "configurations and two language models, reporting top-k accuracy and attributing each "
    "component’s effect.",
    "Implement and integrate the robot platform that embodies the brain: camera-based patient "
    "recognition, bilingual voice input and output, and six-servo motion driven through an ESP32 "
    "and a PCA9685 driver, bound to the Concierge so that a single consultation runs from "
    "recognition through conversation, reasoning, and a saved visit.",
], key="objectives")

# 1.5 Scope and Delimitations
c.h(2, "Scope and Delimitations")
c.body("This thesis concerns the complete intelligent medical robot: its software brain, its "
       "physical embodiment, and the evaluation of its reasoning.")
c.bullets([
    ("In scope:", "the Concierge (conversation owner); the CDSS reasoning engine (diagnosis, "
     "treatment, and laboratory review); the coordination, gateway, and persistence layers; the "
     "robot platform, comprising camera-based patient recognition, bilingual voice "
     "(speech-to-text and text-to-speech), and six-servo motion through an ESP32 and a PCA9685 "
     "driver, fully designed, implemented, and integrated with the brain (Chapter 5); and a "
     "benchmark-based evaluation of the reasoning."),
    ("Implemented but not quantitatively evaluated:", "the embodiment is delivered as a working, "
     "demonstrable platform, but it is not the subject of a quantitative hardware evaluation; the "
     "only component measured experimentally in this thesis is the clinical reasoning engine, on a "
     "public benchmark. An on-device validation of the robot is identified as future work."),
    ("Delimitations:", "the reasoning is evaluated in English on a public benchmark with a "
     "simulated patient; the system is positioned as decision support that defers final authority "
     "to a licensed clinician and does not prescribe. A red-flag safety layer is part of the "
     "architecture and is documented as the deployment safety boundary; runtime "
     "emergency-escalation policy is treated as deployment work rather than exercised in the "
     "experiments. A clinical trial with real patients is out of scope."),
], key="scope")

# 1.6 Contributions
c.h(2, "Contributions")
c.numbered([
    ("An integrated intelligent medical robot.", "The project designs and implements an integrated "
     "intelligent medical robot that combines embodied human–robot interaction with a "
     "retrieval-augmented clinical decision support system. Camera-based patient recognition, "
     "bilingual speech input and output, and six-servo motion are bound to the Concierge and the "
     "CDSS engine in a single working platform (Chapter 5)."),
    ("A Concierge-as-conversation-owner architecture.", "An LLM agent owns a natural, bilingual "
     "patient conversation and consults a separate CDSS reasoning engine; the patient never "
     "addresses the engine, and interview sufficiency is a shared decision (the engine judges "
     "medical confidence, the Concierge judges information completeness). This separates the "
     "unstructured interview from the structured reasoning, an arrangement the evaluation shows "
     "outperforms a raw language-model interview."),
    ("An extensible, peer-path CDSS.", "A blackboard-coordinated design in which clinical "
     "capabilities are independent units. Extensibility is demonstrated, not merely claimed: a "
     "treatment path, a laboratory-review path, a knowledge-based re-ranking layer, and the "
     "Concierge itself were all added without modifying existing components."),
    ("A controlled, attributable evaluation.", "The reasoning engine is measured on DDXPlus in "
     "interview mode, with and without retrieval, across two models of differing capability, so "
     "that the effect of the reasoning pipeline, the retrieval layer, and the model’s capability "
     "is isolated rather than assumed."),
    ("A practical, bilingual, multi-capability assistant.", "The system diagnoses, gives "
     "treatment guidance with a deterministic medication-safety overlay, and reviews laboratory "
     "results against a deterministic clinical reference to update the working diagnosis, forming "
     "the brain of the fully implemented medical-assistant robot."),
], key="contrib")

# 1.7 Thesis Organization
c.h(2, "Thesis Organization")
c.body("The remainder of this thesis is organized as follows. Chapter 2 reviews the theoretical "
       "framework and related work: Large Language Models, Retrieval-Augmented Generation, "
       "medical reasoning and conversational diagnosis, multi-agent architectures, and the "
       "benchmark and baselines used for comparison. Chapter 3 presents the system design and "
       "architecture, including the blackboard state model, the parallel executor, the model "
       "gateway, the router and peer-path contract, the diagnosis, treatment, and "
       "laboratory-review capabilities, and the Concierge layer that owns the conversation. "
       "Chapter 4 details the implementation of that software. Chapter 5 describes the robot "
       "platform, the hardware and the vision, voice, and motion modules that embody the brain, "
       "and the robot consultation workflow that binds them to the Concierge. Chapter 6 describes "
       "the experimental setup and reports the results on DDXPlus across configurations and "
       "models. Chapter 7 discusses the findings and their implications, sets out the future work, "
       "including the on-device validation of the robot platform, and concludes the thesis.")

c.save(OUT)
print("wrote", OUT)
