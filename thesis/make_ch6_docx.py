# -*- coding: utf-8 -*-
"""
thesis/make_ch6_docx.py
-----------------------
Chapter 7 (Conclusion and Recommendations) -> thesis/Chapter_7_Conclusion.docx.
Sabratha standard, auto-numbered headings, one roadmap figure. Consistent with the APPROVED
results only (no open-book / extraction-bottleneck / commercial-baseline claims). The robot
embodiment is presented as designed and implemented (Chapter 5); its on-device quantitative
validation is future work.
Run: python thesis/make_ch6_docx.py
"""
from __future__ import annotations
import os
from _thesis_style import ChapterDoc

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "Chapter_7_Conclusion.docx")

c = ChapterDoc(7, "CONCLUSION AND RECOMMENDATIONS")

# 6.1 Conclusion
c.h(2, "Conclusion")
c.body("This thesis set out to design and implement a complete bilingual medical-assistant robot, "
       "and to evaluate its reasoning engine on a public benchmark: an embodied platform in which "
       "a Concierge owns the patient conversation, a separate Clinical Decision Support System "
       "(CDSS) reasoning engine performs the medical reasoning, and a physical embodiment lets the "
       "robot see, listen, speak, and move. That aim has been met. A complete, layered software "
       "system was built, comprising a shared blackboard divided by lifetime, a domain-agnostic "
       "parallel executor, a provider-agnostic model gateway, a documented safety layer, a router "
       "with a peer-path contract, a diagnosis path with a parallel evidence milestone, treatment "
       "and laboratory-review paths, and a Concierge that owns the bilingual conversation above the "
       "reasoning engine. On top of this software, the robot platform of Chapter 5 was fully "
       "designed and implemented: a vision module that recognises the patient, a bilingual voice "
       "module that listens and speaks, and a motion module that drives six servo motors through "
       "an ESP32 and a PCA9685 driver, all bound to the Concierge by an orchestrator and designed "
       "to run on a Raspberry Pi 5 or a development laptop.")
c.body("The reasoning engine was evaluated on the DDXPlus benchmark in interview mode, across "
       "three configurations and two language models. The results showed that the full system, "
       "particularly with retrieval-augmented generation enabled, is more accurate than a raw "
       "language-model interview at every rank; that retrieval improves coverage at the deeper "
       "ranks; and that the underlying model's capability is the decisive factor, since the same "
       "architecture is far more accurate with a capable hosted model than with a smaller local "
       "one. These findings support the value of the structured reasoning pipeline and the "
       "retrieval layer that the architecture provides.")
c.body("Beyond the measured accuracy, the work makes five contributions. First, it designs and "
       "implements an integrated intelligent medical robot that combines embodied human–robot "
       "interaction with a retrieval-augmented clinical decision support system: camera-based "
       "patient recognition, bilingual speech input and output, and six-servo motion are bound to "
       "the Concierge and the CDSS engine in a single working platform. Second, it presents a "
       "Concierge-as-conversation-owner architecture, in which an agent owns a natural, bilingual "
       "patient conversation and consults the reasoning engine through a narrow facade, with "
       "interview sufficiency decided jointly by the engine's confidence and the Concierge's "
       "judgement of completeness. Third, it presents an extensible, peer-path CDSS whose "
       "extensibility is demonstrated rather than asserted: a treatment path, a laboratory-review "
       "path, a knowledge-base re-ranking layer, and the Concierge itself were all added without "
       "modifying existing components. Fourth, it provides a controlled evaluation that attributes "
       "the effect of the reasoning pipeline, the retrieval layer, and the model's capability "
       "separately. Fifth, it delivers a practical, bilingual, multi-capability assistant that "
       "diagnoses, gives treatment guidance with a deterministic medication-safety overlay, and "
       "reviews laboratory results against a deterministic clinical reference, forming the brain "
       "of the fully implemented medical-assistant robot.")

# 6.2 Recommendations
c.h(2, "Recommendations and Future Work")
c.body("The work suggests several directions for future development, organized below from the "
       "on-device validation of the now-implemented robot to the broadening of the evaluation and "
       "the path to clinical deployment.")

c.h(3, "On-Device Validation of the Robot Platform")
c.body("The robot platform of Chapter 5 is fully designed, implemented, and integrated: vision-"
       "based patient recognition, bilingual voice, and six-servo motion are all built and bound "
       "to the Concierge, as summarised in Figure 7-1. What remains is not their construction but "
       "their systematic on-device validation. A first direction is a quantitative, end-to-end "
       "demonstration on the target hardware: measuring face-recognition accuracy under realistic "
       "lighting, speech-recognition accuracy for Arabic and English speakers, the latency of a "
       "full spoken turn on a Raspberry Pi 5, and the reliability of the motion link. A second is "
       "a small usability study of the embodied interaction itself, since the value of a robot "
       "over a screen lies in how patients respond to its presence. These would turn the "
       "implemented platform into an empirically characterised one, complementing the benchmark "
       "evaluation of the reasoning engine reported in Chapter 6.")
c.figure("fig6_1_roadmap.png", 1, "The robot platform: implemented capabilities (vision, voice, "
         "and motion, all integrated with the brain) and the on-device validation that remains as "
         "future work.", width_cm=15.0)

c.h(3, "Strengthening the Interview and the Bilingual Evaluation")
c.body("Two improvements to the evaluation would strengthen the conclusions. First, the Concierge "
       "was designed and implemented but was not separately benchmarked; an end-to-end evaluation "
       "of the Concierge-led interview, against the diagnosis path's own interview, would measure "
       "the value the conversation owner adds. Second, the present evaluation is in English and "
       "uses a patient simulator drawn from the same model family as the diagnoser; evaluating in "
       "Arabic, and with a simulator from a different model family, would reduce the optimism that "
       "a shared vocabulary may introduce and would test the bilingual claim directly.")

c.h(3, "The Knowledge Base and Broader Evaluation")
c.body("The evaluation could be broadened along several axes: beyond the non-emergent subset, to "
       "a larger number of cases, and with repeated runs and confidence intervals so that small "
       "differences can be distinguished from run-to-run noise. The calibration of the working "
       "diagnosis, for which the harness already computes the relevant measures, should also be "
       "reported, since a decision-support tool is only trustworthy if its stated confidence is "
       "well calibrated. Finally, the disease knowledge base used by the re-ranking layer would "
       "be more defensible if its priors were grounded in empirical data rather than derived from "
       "a language model's clinical knowledge.")

c.h(3, "Toward Clinical Deployment")
c.body("Several steps separate the current research prototype from clinical use. The safety "
       "layer, which is present and documented but inactive during the experiments, would need to "
       "be activated, together with a runtime emergency-escalation policy. The clinician-approval "
       "workflow for the generated report, which the architecture anticipates by creating every "
       "report in a pending-approval state, would need to be implemented so that no report "
       "carries authority until a licensed clinician signs it. Ultimately, a study with real "
       "users and clinicians, rather than a simulated patient, would be required to validate the "
       "system as a decision-support aid in practice. Throughout, the system must remain "
       "positioned as support for a licensed clinician and not as a replacement for medical "
       "judgement.")

# 6.3 Concluding remarks
c.h(2, "Concluding Remarks")
c.body("This thesis demonstrated that a capable but non-deterministic language model can be "
       "embedded in a disciplined, extensible, and evaluable architecture, and given a body, to "
       "form a complete bilingual medical-assistant robot. By separating the patient-facing "
       "conversation from the medical reasoning, coordinating every component through a shared "
       "blackboard, depending on abstractions rather than concrete providers, and handling the "
       "safety-critical decisions deterministically, the system turns a capable model into a "
       "structured assistant whose behaviour can be reasoned about, extended, and measured. That "
       "reasoning core was then embodied: a vision, voice, and motion platform was implemented and "
       "integrated so that the assistant recognises the patient, converses bilingually by speech, "
       "and moves as it speaks. The evaluation showed that the underlying structure adds value "
       "over an unstructured language-model interview, and the implemented robot platform shows "
       "how that structured brain becomes an embodied medical-assistant robot, leaving its "
       "on-device validation and a clinical study as the natural next steps.")

c.save(OUT)
print("wrote", OUT)
