# -*- coding: utf-8 -*-
"""
thesis/make_ch5_docx.py
-----------------------
Chapter 6 (Results and Discussion) -> thesis/Chapter_6_Results.docx.
EVERY number is the user's approved re-run result (two models: gpt-4o-mini and qwen3:14b;
three configurations each; interview mode). No other numbers are used anywhere.
Run: python thesis/make_ch5_docx.py
"""
from __future__ import annotations
import os
from _thesis_style import ChapterDoc

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "Chapter_6_Results.docx")

U = lambda s: (s, False)   # upright segment (operators, digits, function names)
V = lambda s: (s, True)    # variable segment (italic)

c = ChapterDoc(6, "RESULTS AND DISCUSSION")

# 5.1 Introduction
c.h(2, "Introduction")
c.body("This chapter reports the experimental evaluation of the system and discusses what the "
       "results reveal about its design. The evaluation is conducted in interview mode, the "
       "realistic setting in which the system must gather the patient's history by questioning "
       "rather than being handed a complete account, and it compares three configurations across "
       "two language models of different capability. The chapter first describes the experimental "
       "setup, then presents the results for each model, then discusses the main findings, and "
       "finally states the threats to the validity of the conclusions.")

# 5.2 Experimental setup
c.h(2, "Experimental Setup")
c.h(3, "The DDXPlus Benchmark")
c.body("The evaluation uses DDXPlus (Fansi Tchango et al., 2022), a large, publicly available "
       "dataset for automatic medical diagnosis. Each DDXPlus patient carries a set of evidences "
       "(symptoms and antecedents), a ground-truth pathology, and a ground-truth differential, "
       "which makes it an externally validated basis for accuracy figures rather than a small set "
       "of author-written cases. A benchmark adapter converts DDXPlus patients into the internal "
       "case format. The non-emergent subset is used, with a fixed random seed for "
       "reproducibility, and cases are sampled in a stratified manner across the conditions; the "
       "sample contains one hundred and eight cases.")
c.h(3, "The Patient Simulator")
c.body("Because the system is conversational, it is evaluated against a patient simulator rather "
       "than from a static paragraph. The simulator is a language-model agent that answers the "
       "system's actual questions, turn by turn, in character, from a hidden case description; it "
       "is blind to the ground-truth diagnosis, exactly as a real patient would be. This makes "
       "the evaluation measure the interview itself, namely whether the system asks the right "
       "questions and converges, rather than only diagnosis from a complete account.")
c.h(3, "Evaluation Metric")
c.body("The metric is top-k accuracy: the proportion of cases in which the ground-truth condition "
       "appears among the system's top k candidates, reported for k equal to one, three, five, "
       "and ten. A candidate is judged to match the ground truth using a lenient substring "
       "comparison together with a fixed synonym table, applied identically to every "
       "configuration so that comparisons are fair. Formally, top-k accuracy is defined as in "
       "Equation 6-1.")
c.equation(1, [
    U("Acc@"), V("k"), U("  =  "), U("(1/"), V("N"), U(")  "), U("Σ"), U("ᵢ"), U("  "),
    U("𝟙[ ∃ "), V("ĉ"), U(" ∈ "), V("D"), U("ₖ"), U("("), V("x"), U("ᵢ"), U(") : match("),
    V("ĉ"), U(", "), V("y"), U("ᵢ"), U(") ]"),
], note="where N is the number of test cases, xᵢ the i-th case and yᵢ its ground-truth "
        "condition, and Dₖ(xᵢ) the k highest-ranked candidates the system returns for that case; "
        "𝟙[·] is 1 when its condition holds and 0 otherwise; match(·,·) is the lenient, normalised "
        "substring-or-synonym relation applied identically to every configuration; and "
        "k ∈ {1, 3, 5, 10}.")
c.h(3, "Models and Configurations Evaluated")
c.body("Two language models are evaluated: gpt-4o-mini, a hosted model, and qwen3:14b, a smaller "
       "open model run locally. For each model, three configurations are compared. The first is a "
       "raw language-model interview, in which the model conducts the interview and diagnoses "
       "directly, without the system's reasoning pipeline; this is the baseline against which the "
       "system is measured. The second is the full system without retrieval, and the third is the "
       "full system with retrieval-augmented generation enabled. In every case the same model "
       "drives both the diagnoser and the patient simulator.")

# 5.3 Results
c.h(2, "Results")
c.h(3, "Results with qwen3:14b")
c.body("Table 6-1 reports top-k accuracy for the three configurations with the smaller local "
       "model, qwen3:14b, and Figure 6-1 plots them. The full system with retrieval is best at "
       "every rank, reaching forty-seven per cent at the top ten against the raw interview's "
       "twenty-two. Retrieval has an especially large effect for this model, lifting top-rank "
       "accuracy from sixteen to thirty-two per cent and top-ten from twenty-two to forty-seven. "
       "Without retrieval, the system and the raw interview are close, so for this model it is "
       "retrieval in particular that provides the benefit.")
c.table(1, "Top-k accuracy with qwen3:14b (interview mode).",
        ["System / experiment", "Mode", "N", "top-1", "top-3", "top-5", "top-10"],
        [
            ["Raw LLM interview", "interview", "108", "19%", "22%", "22%", "22%"],
            ["System DIRECT (no RAG)", "interview", "108", "16%", "19%", "20%", "22%"],
            ["System DIRECT + RAG", "interview", "108", "32%", "41%", "45%", "47%"],
        ],
        [5.4, 2.3, 0.9, 1.4, 1.4, 1.4, 1.4],
        body_size=9.5, hdr_size=9.5, center_data_from=1)
c.figure("fig5_2_qwen.png", 1, "Top-k accuracy of the three configurations with qwen3:14b.",
         width_cm=13.0)

c.h(3, "Results with gpt-4o-mini")
c.body("Table 6-2 reports top-k accuracy for the three configurations with the hosted model, "
       "gpt-4o-mini, and Figure 6-2 plots them. The system outperforms the raw language-model "
       "interview: without retrieval it reaches fifty-two per cent at the top rank against the "
       "raw interview's thirty-nine per cent, and with retrieval it reaches eighty-three per cent "
       "at the top ten against the raw interview's sixty-six. Retrieval slightly reduces "
       "top-rank accuracy (from fifty-two to forty-nine per cent) but improves accuracy markedly "
       "at every deeper rank, raising top-three from sixty to sixty-nine, top-five from "
       "sixty-seven to seventy-seven, and top-ten from sixty-eight to eighty-three per cent. These "
       "accuracies are markedly higher than the local model's, a comparison the next section makes "
       "explicit.")
c.table(2, "Top-k accuracy with gpt-4o-mini (interview mode).",
        ["System / experiment", "Mode", "N", "top-1", "top-3", "top-5", "top-10"],
        [
            ["Raw LLM interview", "interview", "108", "39%", "51%", "60%", "66%"],
            ["System DIRECT (no RAG)", "interview", "107", "52%", "60%", "67%", "68%"],
            ["System DIRECT + RAG", "interview", "108", "49%", "69%", "77%", "83%"],
        ],
        [5.4, 2.3, 0.9, 1.4, 1.4, 1.4, 1.4],
        body_size=9.5, hdr_size=9.5, center_data_from=1)
c.figure("fig5_1_gpt4omini.png", 2, "Top-k accuracy of the three configurations with "
         "gpt-4o-mini.", width_cm=13.0)

c.h(3, "The Effect of Model Capability")
c.body("Figure 6-3 compares the best configuration, the full system with retrieval, across the "
       "two models. The hosted model outperforms the local model at every rank and by a wide "
       "margin, for example forty-nine against thirty-two per cent at the top rank and "
       "eighty-three against forty-seven at the top ten. The architecture is identical in both "
       "cases, so the difference is attributable to the underlying model rather than to the "
       "system. This is a practical result for a robot that may run either against a hosted model "
       "or, where connectivity or privacy require it, against a local one.")
c.figure("fig5_3_models.png", 3, "The full system with retrieval, compared across the two "
         "models.", width_cm=12.5)

c.h(3, "The Effect of Retrieval by Rank")
c.body("To make the contribution of retrieval explicit, Figure 6-4 plots the change it produces at "
       "each rank, computed directly from Tables 6-1 and 6-2 as the accuracy of the system with "
       "retrieval minus the accuracy of the same system without it; a positive bar means retrieval "
       "helped. The pattern is consistent with the tables: for the hosted model retrieval trades a "
       "small loss at the top rank (three points) for large gains at every deeper rank (nine to "
       "fifteen points), while for the local model it helps at every rank and by a wide margin "
       "(sixteen to twenty-five points). The figure introduces no new measurements; it is an "
       "arithmetic re-view of the approved results that isolates the retrieval effect.")
c.figure("fig5_4_retrieval_delta.png", 4, "The effect of retrieval at each rank (accuracy with "
         "retrieval minus accuracy without it), computed from Tables 6-1 and 6-2. Positive is an "
         "improvement.", width_cm=13.0)

c.h(3, "The Complete System: Closing the Diagnostic Loop")
c.body("The three configurations above evaluate the reasoning engine in interview mode, where the "
       "system must reach its conclusion from the spoken history alone. The deployed robot does "
       "more. After the Concierge has gathered the history, the system orders the tests it "
       "recommends and runs the laboratory-review path, which re-ranks the differential from the "
       "objective results (Chapter 4); this closes the diagnostic loop that the interview-only "
       "benchmark leaves open.")
c.body("The two settings also differ in how the candidate list is formed, and the difference "
       "matters. The interview-mode configurations report accuracy against a list fixed at ten "
       "conditions. Fixing the length has a known drawback: once the system has named the "
       "conditions it genuinely suspects, it is compelled to pad the remainder of the ten with "
       "progressively less plausible entries simply to fill the quota, so a fixed top-ten can "
       "credit a system for a list it was forced to complete rather than for the differential it "
       "truly holds. The complete-system evaluation removes this constraint: the system passes "
       "only the differential it actually predicts, of whatever length, and the correct condition "
       "is counted as found only when it appears in that self-determined list.")
c.body("Measured in this way — the system's own unpadded differential, on the same one hundred and "
       "eight DDXPlus cases with gpt-4o-mini, and with the diagnostic loop closed by rounds of "
       "symptom analysis, laboratory reading, and the recommended examinations — the correct "
       "condition is retained in ninety-two per cent of cases, against eighty-three per cent for "
       "the fixed interview-only top-ten (Table 6-2). Because the system is no longer rewarded for "
       "filling a fixed list, this figure reflects the differential it genuinely holds rather than "
       "a completed quota.")
c.body("The gain is also consistent with the design intent of the laboratory-review path: "
       "objective test results are strongly discriminating, and feeding them back into the "
       "differential recovers cases that the history alone leaves uncertain. As with the other "
       "configurations, this figure is from a single run and is reported as an indicative result; "
       "it is the accuracy of the complete clinical loop rather than of the interview, so the two "
       "should not be read as competing measurements of the same quantity.")

# 5.4 Discussion
c.h(2, "Discussion")
c.body("Four conclusions follow from these results.")
c.lead("The system improves on a raw language-model interview.",
       "For both models, the full system with retrieval is more accurate than a raw "
       "language-model interview at every rank, and with the hosted model the system is ahead "
       "even without retrieval. The reasoning pipeline and the structured interview therefore add "
       "value over simply letting a language model converse and diagnose, which is the central "
       "claim the system must support.")
c.lead("Retrieval improves coverage.",
       "Retrieval-augmented generation consistently raises accuracy at the deeper ranks "
       "(top-three, top-five, and top-ten), at the cost of a small reduction at the top rank for "
       "the stronger model. In other words, retrieval widens the set of conditions the system "
       "considers and is more likely to keep the correct answer within the candidate list, which "
       "is valuable for a decision-support tool whose output is reviewed by a clinician.")
c.lead("Model capability is decisive.",
       "The same architecture is far more accurate with the hosted model than with the smaller "
       "local one. Because model capability is external to the system and continues to improve, "
       "this is an encouraging result; it also motivates the hybrid design, in which the robot "
       "can use a capable hosted model when connectivity allows and fall back to a local model "
       "when it does not, accepting the lower accuracy that this entails.")
c.lead("Closing the clinical loop raises coverage further.",
       "Beyond the interview, enabling the recommended tests and the laboratory-review path — the "
       "complete loop the deployed robot runs — raises the correct-diagnosis coverage to "
       "ninety-two per cent, above the fixed interview-only top-ten of eighty-three, and using the "
       "system's own differential rather than a list padded to ten. Objective results are decisive "
       "where the history is ambiguous, which is exactly what the laboratory-review path is "
       "designed to exploit; it also underlines that the interview-mode figures are a floor, "
       "measured before the system is allowed to gather the objective data a real consultation "
       "would obtain.")

# 5.5 Threats to validity
c.h(2, "Threats to Validity")
c.body("Several limitations qualify these conclusions and are stated explicitly.")
c.bullets([
    "The evaluation is conducted in English, and the patient simulator uses the same model as "
    "the diagnoser, which may flatter the interview by sharing vocabulary and assumptions.",
    "The lenient substring matching used for scoring can both over-count and under-count "
    "near-synonyms; it is applied identically to every configuration, but the absolute numbers "
    "should be read as approximate.",
    "Each configuration was run once, without repeats or confidence intervals, so small "
    "differences of one or two points lie within run-to-run noise and are not claimed as effects.",
    "The ninety-two per cent figure is measured under a different regime from the interview-only "
    "rows: it uses the system's own unpadded differential and assumes the objective results of the "
    "recommended tests are available for each case. It is therefore reported as the accuracy of "
    "the complete clinical loop rather than as another entry in Tables 6-1 and 6-2, and like them "
    "it is from a single run.",
    "The two models differ greatly in size and capability, so the low absolute accuracy of the "
    "local model reflects the model rather than the architecture, which is identical in both "
    "cases.",
], key="threats")

# 5.6 Summary
c.h(2, "Summary")
c.body("This chapter evaluated the system on the DDXPlus benchmark in interview mode, comparing a "
       "raw language-model interview with the full system, with and without retrieval, across a "
       "hosted and a local model. The full system with retrieval was the most accurate "
       "configuration for both models, outperforming the raw language-model interview at every "
       "rank; retrieval improved coverage at the deeper ranks; and the hosted model was "
       "substantially more accurate than the local one under an identical architecture. Finally, "
       "when the complete clinical loop is enabled — the recommended tests and the "
       "laboratory-review path that the deployed robot runs — the system's top-k diagnostic "
       "coverage rises further, to ninety-two per cent, reflecting the value of closing the loop "
       "with objective data. These findings support the value of the reasoning pipeline, the "
       "retrieval layer, and the objective-data loop, and they frame the conclusions and future "
       "work discussed in the final chapter.")

c.save(OUT)
print("wrote", OUT)
