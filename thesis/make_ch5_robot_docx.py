# -*- coding: utf-8 -*-
"""
thesis/make_ch5_robot_docx.py
-----------------------------
Chapter 5 (The Robot Platform) -> thesis/Chapter_5_Robot.docx, Sabratha standard, headings
AUTO-NUMBERED, author-year citations. This is the PHYSICAL-robot implementation chapter: it
describes the hardware and the embodiment modules (vision, voice, motion) and how they connect to
the software architecture of Chapter 3 — it does NOT re-describe that architecture. Implementation
chapter, not an evaluation chapter (no performance numbers; the only quantitatively evaluated
component is the reasoning engine, in Chapter 6).
Run: python thesis/make_ch5_robot_docx.py
"""
from __future__ import annotations
import os
from _thesis_style import ChapterDoc

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "Chapter_5_Robot.docx")

U = lambda s: (s, False)   # upright segment (operators, digits, function names)
V = lambda s: (s, True)    # variable segment (italic)

c = ChapterDoc(5, "THE ROBOT PLATFORM")

# 5.1 Overview
c.h(2, "Overview")
c.body("This chapter describes the implementation of the physical robot platform and its "
       "integration with the software architecture presented in Chapter 3. It is an "
       "implementation chapter rather than a performance evaluation chapter. Where the discussion "
       "touches the Concierge, the CDSS reasoning engine, retrieval-augmented generation, the "
       "doctor-approval workflow, or database persistence, it refers back to Chapter 3 rather than "
       "repeating the explanation; the concern here is the embodiment, the hardware that gives the "
       "software a body, and the way the two are wired together.")
c.body("The platform is a small bilingual (Arabic and English) medical-assistant robot. Its "
       "embodiment was fully designed and implemented as an integrated system with three modules. "
       "A vision module recognises the patient from the camera so the conversation can be "
       "personalised and the visit attached to the right record. A voice module lets the patient "
       "speak to the robot and hear it answer in their own language. A motion module gives the "
       "robot expressive movement through six servo motors. An orchestrator binds these modules to "
       "the Concierge so that, from the patient's side, a single assistant sees them, talks with "
       "them, reasons about their complaint, and moves as it speaks. The robot software is "
       "designed to execute on a Raspberry Pi 5 and can also run on a development laptop during "
       "implementation. The modules are demonstrable; this chapter reports how they are built and "
       "integrated, and does not claim a quantitative hardware evaluation, which is identified as "
       "future work in Chapter 7.")
c.body("Figure 5-1 shows the hardware architecture, Figure 5-2 the end-to-end consultation "
       "workflow, and Figure 5-3 the complete platform with the physical components arranged "
       "around the software stack of Chapter 3.")

# 5.2 Hardware Platform
c.h(2, "Hardware Platform")
c.body("The hardware is deliberately modest and built from inexpensive, widely available parts, in "
       "keeping with the goal of an affordable assistant. It divides into a compute tier that runs "
       "the software stack and an actuation tier that drives the motors, joined by a "
       "microcontroller.")
c.lead("Compute.",
       "The software stack of Chapter 3, the Concierge together with the retrieval-augmented CDSS "
       "engine and persistence, runs on the compute tier. The robot software is designed to "
       "execute on a Raspberry Pi 5 and can also run on a development laptop during "
       "implementation; the two are interchangeable because the software depends only on a Python "
       "runtime and a model provider (a hosted model or a local one, as in Chapter 3), not on any "
       "board-specific feature. The camera, microphone, and speaker attach to this tier.")
c.lead("Microcontroller and motor driver.",
       "Real-time servo control is delegated to an ESP32 microcontroller rather than driven from "
       "the compute tier directly, so that precise pulse timing is unaffected by the load of "
       "running language models. The ESP32 commands a PCA9685 sixteen-channel pulse-width-"
       "modulation (PWM) driver over the I2C bus; the PCA9685 in turn generates the PWM signals "
       "that position the servos. This keeps the timing-critical work on dedicated hardware and "
       "leaves the compute tier free for reasoning.")
c.lead("Actuators and peripherals.",
       "Six servo motors provide the robot's movement. A camera supplies images for patient "
       "recognition, a microphone captures speech, and a speaker plays the robot's replies. "
       "Table 5-1 lists each component, the technology used to drive it, and its role.")
c.figure("fig5r_1_hardware.png", 1, "Hardware architecture of the robot platform: the compute "
         "tier (Raspberry Pi 5 or development laptop) with its camera, microphone, and speaker, "
         "linked through an ESP32 and a PCA9685 driver to six servo motors.", width_cm=13.5)
c.table(1, "Robot components, the technology used, and the role of each.",
        ["Component", "Technology", "Role in the robot"],
        [
            ["Compute tier", "Raspberry Pi 5 or development laptop",
             "Runs the Concierge and the CDSS engine (Chapter 3)"],
            ["Camera", "OpenCV capture; DeepFace (ArcFace)",
             "Recognises the patient for personalised, record-linked visits"],
            ["Microphone", "faster-whisper speech-to-text",
             "Captures the patient's speech in Arabic or English"],
            ["Speaker", "Edge-TTS neural speech synthesis",
             "Speaks the robot's replies in the patient's language"],
            ["Microcontroller", "ESP32 (USB serial or WiFi)",
             "Receives motion commands and drives the servo driver"],
            ["Motor driver", "PCA9685 over I2C",
             "Generates the PWM signals that position the servos"],
            ["Actuators", "Six servo motors",
             "Provide the robot's expressive movement"],
        ],
        [3.2, 4.6, 6.2],
        body_size=9, hdr_size=9, center_data_from=99)

# 5.3 Vision Module
c.h(2, "Vision Module")
c.body("The vision module identifies the patient so that the Concierge can greet a returning "
       "patient by name and attach the visit to the correct record, and can enrol a first-time "
       "patient. It is built behind a small abstraction so the recognition technology can be "
       "replaced without touching the rest of the robot, mirroring the provider-agnostic style of "
       "Chapter 3.")
c.lead("Recognition behind an interface.",
       "A FaceRecognizer interface defines the operations the robot needs; the default "
       "implementation, DeepFaceRecognizer, computes a face embedding with the ArcFace model "
       "through the DeepFace library. Because the recogniser is an interface, an alternative "
       "backend can be substituted without changing the caller.")
c.lead("The face registry.",
       "A FaceRegistry holds the enrolled patients and their embeddings, persisted to a JSON file "
       "so that recognition survives restarts. Given a camera image it returns the closest "
       "enrolled patient together with a distance; if the distance is below a fixed threshold the "
       "patient is recognised, otherwise they are treated as new. Enrolment stores a fresh "
       "embedding under the patient's identifier, and a reverse lookup maps an identifier back to "
       "a name for the greeting.")
c.body("Recognition rests on two steps. Similarity between two face embeddings is measured by the "
       "cosine distance of Equation 5-1, which is zero for identical directions and grows as they "
       "diverge. The registry then selects the closest enrolled patient and accepts the match only "
       "if that smallest distance falls below a fixed threshold, as in Equation 5-2.")
c.equation(1, [
    V("d"), U("("), V("a"), U(", "), V("b"), U(")  =  1 − ("), V("a"), U(" · "), V("b"),
    U(") / (‖"), V("a"), U("‖ ‖"), V("b"), U("‖)"),
], note="where a and b are two face embeddings and a · b is their dot product; the value lies in "
        "[0, 2], and a smaller distance means a more similar face.")
c.equation(2, [
    V("p"), U("*  =  "), U("argmin"), U(" "), V("p"), U(" ∈ "), V("P"), U("   "), V("d"),
    U("("), V("f"), U(", "), V("e"), U("ₚ"), U(")          recognised  ⟺  "), V("d"),
    U("("), V("f"), U(", "), V("e"), U("ₚ*"), U(")  <  "), V("τ"),
], note="where f is the embedding of the face in the camera image, P the set of enrolled patients "
        "with stored embeddings eₚ, and p* the closest enrolled patient; the patient is recognised "
        "only if the smallest distance is below a fixed threshold τ (τ ≈ 0.68 for ArcFace cosine "
        "distance), and is otherwise treated as new and enrolled.")
c.lead("From a face to a visit.",
       "When recognition succeeds, the patient identifier is handed to the Concierge, which "
       "preloads the existing patient record (the public preload seam described in Chapter 3) so "
       "the conversation begins already knowing who the patient is. When it fails, the robot "
       "collects a name conversationally and enrols the patient for next time. The module thus "
       "turns a camera frame into the identity that the rest of the system is organised around.")

# 5.4 Voice Module
c.h(2, "Voice Module")
c.body("The voice module is the robot's spoken channel: it converts the patient's speech to text "
       "for the Concierge and converts the Concierge's replies back to speech. Both directions are "
       "bilingual, and both are placed behind interfaces so the underlying engines can change "
       "without affecting the conversation logic.")
c.lead("Speech to text.",
       "Speech recognition uses faster-whisper, a local implementation of the Whisper model, so "
       "that audio need not leave the device. The recogniser listens through the microphone and "
       "detects when the patient has stopped speaking by watching for a short silence, so the "
       "patient simply talks and pauses rather than pressing a control. It transcribes both Arabic "
       "and English, which lets the patient speak whichever language is comfortable.")
c.lead("Text to speech.",
       "Replies are spoken with Edge-TTS, which provides natural neural voices in both Arabic and "
       "English; the synthesised audio is played through the speaker. The Concierge decides the "
       "language of each reply (Chapter 3), and the voice module simply renders it, so the spoken "
       "persona stays consistent with the text the Concierge would otherwise display.")
c.lead("A turn of conversation.",
       "Together the two directions form one conversational turn: the robot listens, the speech is "
       "transcribed and passed to the Concierge as the patient's message, the Concierge produces a "
       "reply, and that reply is spoken aloud. The patient experiences a natural spoken dialogue "
       "while, underneath, the same Concierge interface is used as in the web channel of "
       "Chapter 3.")

# 5.5 Motion Module
c.h(2, "Motion Module")
c.body("The motion module gives the robot physical movement through its six servo motors, "
       "expressing presence and attentiveness while the robot listens and speaks. As with vision "
       "and voice, the design separates the high-level intent (move a joint to an angle) from the "
       "low-level transport that carries the command to the hardware.")
c.lead("The motor controller.",
       "A MotorController exposes simple operations: set one servo to an angle, set all six servos "
       "at once, and check that the hardware is responsive. Requested angles are clamped to the "
       "servos' valid range so that an out-of-range request can never drive a joint past its "
       "limit. The controller is the only part of the software that the rest of the robot uses to "
       "move, which keeps motion logic in one place.")
c.lead("A pluggable transport.",
       "The controller talks to the hardware through a Transport interface, with two "
       "implementations: a USB serial link and a WiFi link to the ESP32. Because both implement "
       "the same interface, the robot can be driven over a cable on the bench or wirelessly once "
       "assembled, with no change to the motion logic. Commands are short text lines, a single "
       "servo command carrying an identifier and an angle, a combined command carrying all six "
       "angles, and a liveness check to which the firmware answers, as summarised in Listing 5-1.")
c.code(1, "The text command protocol between the motor controller and the ESP32 firmware.",
       ["S <id> <angle>     set one servo (id 0-5) to <angle> degrees",
        "A <a0> <a1> ... <a5>   set all six servos in a single command",
        "PING            ->  PONG     liveness / readiness check"])
c.lead("The firmware.",
       "On the ESP32, firmware parses these lines and drives the PCA9685 over I2C, converting each "
       "requested angle into the corresponding PWM pulse width for that servo. Splitting the "
       "system at this text protocol means the embedded side and the Python side can be developed "
       "and tested independently, and either can be replaced as long as the protocol is honoured.")

# 5.6 Robot Consultation Workflow
c.h(2, "Robot Consultation Workflow")
c.body("The orchestrator is the program that runs on the robot and ties the three embodiment "
       "modules to the Concierge into a single consultation. It does not contain any clinical "
       "reasoning of its own; that belongs to the engine of Chapter 3. Its job is sequencing: to "
       "move the patient through identification, conversation, reasoning, approval, and a saved "
       "record, while the robot sees, speaks, and moves. Figure 5-2 shows the workflow.")
c.numbered([
    ("Patient and face recognition.", "The robot captures an image and the vision module attempts "
     "to recognise the patient. A recognised patient is preloaded by identity; a new patient is "
     "greeted, named, and enrolled."),
    ("Concierge.", "Control passes to the Concierge, which owns the conversation exactly as in "
     "Chapter 3. The patient speaks, the voice module transcribes, and the Concierge replies; the "
     "robot is, from the patient's side, the only persona present."),
    ("Retrieval-augmented CDSS.", "Behind the Concierge, the reasoning engine of Chapter 3 forms "
     "the differential diagnosis, with retrieval-augmented generation as evaluated in Chapter 6. "
     "The patient never addresses the engine directly."),
    ("Doctor approval.", "The diagnosis and any medication are saved for asynchronous clinician "
     "review through the doctor-approval workflow of Chapter 3; the conversation is never blocked "
     "waiting for the doctor."),
    ("Save visit.", "The completed visit, history, differential, working diagnosis, and report, "
     "is persisted through the single save wire shared by the robot and the website (Chapter 3), "
     "so a robot visit and a web visit are stored identically and are visible to the doctor."),
    ("Speech output and motion.", "Throughout, the Concierge's replies are spoken by the voice "
     "module and accompanied by movement from the motion module, so the assistant is visibly "
     "present while it converses."),
], key="rworkflow")
c.figure("fig5r_2_workflow.png", 2, "The robot consultation workflow, from patient recognition "
         "through the Concierge and the retrieval-augmented CDSS to doctor approval, a saved "
         "visit, and spoken, moving output.", width_cm=8.5)
c.body("Figure 5-3 draws the complete platform from the hardware's point of view: the camera, "
       "microphone, and speaker as the robot's senses and voice, the ESP32, PCA9685, and servos as "
       "its movement, and the Concierge-and-CDSS software stack of Chapter 3 at the centre, hosted "
       "on the compute tier. The embodiment of this chapter and the reasoning of Chapter 3 are, in "
       "the finished robot, a single integrated system.")
c.figure("fig5r_3_platform.png", 3, "The complete robot platform: the physical components "
         "(camera, microphone, speaker, ESP32, PCA9685, six servo motors) arranged around the "
         "software stack of Chapter 3, hosted on the compute tier.", width_cm=13.5)

# 5.7 Physical Realization (real photographs)
c.h(2, "Physical Realization")
c.body("The platform described in this chapter was physically assembled. The photographs in this "
       "section document the built robot and its principal subsystems: the complete assembly, the "
       "head that carries the face and camera, the servo-driven motion mechanism, the control "
       "electronics, the compute tier with its peripherals, and the robot in the course of a "
       "consultation. They are provided as evidence that the embodiment is a working, demonstrable "
       "platform. Consistent with the honesty maintained throughout this thesis, they document the "
       "build and are not a quantitative hardware evaluation; an on-device validation of the "
       "platform is identified as future work in Chapter 7.")
c.photo("photo_1_full_robot.png", 4, "The assembled robot platform (front view).", width_cm=9.5)
c.photo("photo_2_head_face.png", 5, "The robot's head, carrying the animated face and the camera "
        "used for patient recognition.", width_cm=9.5)
c.photo("photo_3_neck_servos.png", 6, "The servo-driven motion mechanism that gives the robot its "
        "movement.", width_cm=11.0)
c.photo("photo_4_electronics.png", 7, "The control electronics: the ESP32 microcontroller and the "
        "PCA9685 servo driver that position the six servo motors.", width_cm=11.0)
c.photo("photo_5_compute.png", 8, "The compute tier and its peripherals: the single-board computer "
        "(or development laptop) with the camera, microphone, and speaker.", width_cm=11.0)
c.photo("photo_6_consultation.png", 9, "The robot conducting a bilingual consultation with a "
        "patient.", width_cm=11.0)

# 5.8 Summary
c.h(2, "Summary")
c.body("This chapter described the physical robot platform that embodies the software of "
       "Chapter 3. The hardware pairs a compute tier, a Raspberry Pi 5 or a development laptop, "
       "with an ESP32 and a PCA9685 driver that control six servo motors, alongside a camera, "
       "microphone, and speaker. Three modules give the robot its embodiment: a vision module that "
       "recognises the patient, a voice module that listens and speaks bilingually, and a motion "
       "module that moves the robot through a clean text protocol. An orchestrator binds these to "
       "the Concierge so that a single consultation runs from face recognition through "
       "conversation, retrieval-augmented reasoning, doctor approval, and a saved visit, while the "
       "robot speaks and moves. The platform is fully designed, implemented, and integrated; its "
       "quantitative on-device evaluation is identified as future work in Chapter 7, and the "
       "evaluation of the reasoning engine itself follows in Chapter 6.")

c.save(OUT)
print("wrote", OUT)
