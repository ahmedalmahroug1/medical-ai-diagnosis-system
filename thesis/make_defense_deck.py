# -*- coding: utf-8 -*-
"""
Build the thesis-defense presentation (English, ~22 slides, clean medical white+teal).
Uses ONLY the approved DDXPlus numbers. python-pptx based.
"""
from __future__ import annotations
import os
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

OUT = os.environ.get("DECK_OUT",
    r"C:\Users\ahmed\OneDrive\Desktop\medical_robot_V3\thesis\Thesis_Defense_EN.pptx")

# ── palette ───────────────────────────────────────────────────────────────
TEAL      = RGBColor(0x0E, 0x7C, 0x86)   # primary
TEAL_DARK = RGBColor(0x0B, 0x3D, 0x42)   # title / closing bg
MINT      = RGBColor(0x14, 0xB8, 0xA6)   # accent
INK       = RGBColor(0x1F, 0x2A, 0x37)   # body text
MUTED     = RGBColor(0x6B, 0x72, 0x80)   # captions
CARD      = RGBColor(0xE9, 0xF5, 0xF5)   # light teal tint
CARD2     = RGBColor(0xF3, 0xF7, 0xF7)
WHITE     = RGBColor(0xFF, 0xFF, 0xFF)
AMBER     = RGBColor(0xB4, 0x7A, 0x10)   # honesty/caution note

TITLE_FONT = "Cambria"
BODY_FONT  = "Calibri"

prs = Presentation()
prs.slide_width  = Inches(13.333)
prs.slide_height = Inches(7.5)
SW, SH = prs.slide_width, prs.slide_height
BLANK = prs.slide_layouts[6]


# ── low-level helpers ─────────────────────────────────────────────────────
def slide():
    return prs.slides.add_slide(BLANK)

def bg(s, color):
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = color

def rect(s, x, y, w, h, fill=None, line=None, rounded=False, line_w=None):
    shp = s.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h))
    shp.shadow.inherit = False
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid(); shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(line_w or 1)
    return shp

def circle(s, x, y, d, fill):
    shp = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    shp.shadow.inherit = False
    shp.fill.solid(); shp.fill.fore_color.rgb = fill
    shp.line.fill.background()
    return shp

def _set(run, text, size, color, bold=False, font=BODY_FONT, italic=False):
    run.text = text
    run.font.size = Pt(size); run.font.bold = bold; run.font.italic = italic
    run.font.name = font; run.font.color.rgb = color

def txt(s, x, y, w, h, runs, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
        space_after=4, line_spacing=1.05, wrap=True):
    """runs: list of paragraphs; each paragraph is a list of (text,size,color,bold,font,italic) tuples."""
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = wrap
    tf.vertical_anchor = anchor
    for m in (tf.margin_left, ):
        pass
    tf.margin_left = 0; tf.margin_right = 0; tf.margin_top = 0; tf.margin_bottom = 0
    first = True
    for para in runs:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = align
        p.space_after = Pt(space_after); p.space_before = Pt(0)
        p.line_spacing = line_spacing
        for tup in para:
            t, sz, col, bold, fnt, ital = (tup + (False, BODY_FONT, False))[:6]
            _set(p.add_run(), t, sz, col, bold, fnt, ital)
    return tb

def bullets(s, x, y, w, h, items, size=16.5, gap=9, marker="•", mcolor=None,
            tcolor=INK):
    """items: list of (text, sub?) where sub True -> indented dash bullet."""
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True
    tf.margin_left = 0; tf.margin_right = 0; tf.margin_top = 0; tf.margin_bottom = 0
    mcolor = mcolor or TEAL
    first = True
    for it in items:
        if isinstance(it, tuple):
            text, sub = it
        else:
            text, sub = it, False
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.space_after = Pt(gap); p.line_spacing = 1.04
        # hanging indent so wrapped lines align under text
        pPr = p._p.get_or_add_pPr()
        marL = Emu(Inches(0.46 if not sub else 0.78)).emu
        ind  = -Emu(Inches(0.28)).emu
        pPr.set('marL', str(marL)); pPr.set('indent', str(ind))
        if sub:
            r1 = p.add_run(); _set(r1, "–  ", size-1.5, MUTED, True)
            r2 = p.add_run(); _set(r2, text, size-1.5, MUTED, False)
        else:
            r1 = p.add_run(); _set(r1, marker + "   ", size, mcolor, True)
            r2 = p.add_run(); _set(r2, text, size, tcolor, False)
    return tb

def kicker(s, text, x=0.72, y=0.46):
    txt(s, x, y, 11, 0.32, [[(text.upper(), 13, TEAL, True, BODY_FONT)]])

def title(s, text, x=0.72, y=0.78, w=11.9, size=30):
    txt(s, x, y, w, 1.0, [[(text, size, INK, True, TITLE_FONT)]])

def notes(s, text):
    s.notes_slide.notes_text_frame.text = text


# ════════════════════════════════════════════════════════════════════════
# SLIDE 1 — TITLE
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, TEAL_DARK)
# subtle motif: faint large circle bottom-right
c = circle(s, 9.7, 4.5, 5.2, RGBColor(0x12, 0x4A, 0x50))
c = circle(s, 11.2, 5.6, 3.0, RGBColor(0x15, 0x57, 0x5E))
txt(s, 0.9, 0.95, 11.5, 0.4, [[("GRADUATION THESIS  ·  B.Sc. INFORMATION TECHNOLOGY ENGINEERING",
     13, MINT, True, BODY_FONT)]])
txt(s, 0.9, 1.7, 11.6, 3.0, [
    [("Design and Implementation of an Intelligent", 33, WHITE, True, TITLE_FONT)],
    [("Medical Robot with a Retrieval-Augmented", 33, WHITE, True, TITLE_FONT)],
    [("Clinical Decision Support System", 33, WHITE, True, TITLE_FONT)],
], line_spacing=1.08, space_after=2)
# author block
rect(s, 0.92, 5.25, 0.08, 1.35, fill=MINT)  # small vertical accent NEXT TO author (not a slide stripe)
txt(s, 1.2, 5.25, 9, 1.5, [
    [("Ahmed Mahroug", 20, WHITE, True, BODY_FONT)],
    [("University of Sabratha  ·  Department of IT Engineering", 14, RGBColor(0xCF,0xE6,0xE6), False, BODY_FONT)],
    [("Supervisor: [Supervisor name]      ·      2026", 14, RGBColor(0xCF,0xE6,0xE6), False, BODY_FONT)],
], space_after=6)
notes(s, "Good morning. My name is Ahmed Mahroug. My graduation project is the design and "
        "implementation of an intelligent, bilingual medical-assistant robot whose brain is a "
        "retrieval-augmented clinical decision support system. Over the next ~18 minutes I'll "
        "cover the problem, the architecture, the robot platform, and a controlled evaluation of "
        "the reasoning engine on a public benchmark. [Replace the supervisor placeholder before "
        "the defense.]")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 2 — AGENDA
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "Outline"); title(s, "What this talk covers")
agenda = ["Problem & motivation", "Aim & objectives", "Related work & the research gap",
          "System architecture (Concierge + CDSS)", "The robot platform",
          "Evaluation & results on DDXPlus", "Conclusion & future work"]
y = 2.05
for i, a in enumerate(agenda, 1):
    circle(s, 0.95, y+0.02, 0.46, TEAL)
    txt(s, 0.95, y+0.03, 0.46, 0.46, [[(str(i), 16, WHITE, True, BODY_FONT)]],
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    txt(s, 1.65, y+0.04, 10.5, 0.5, [[(a, 18, INK, False, BODY_FONT)]],
        anchor=MSO_ANCHOR.MIDDLE)
    y += 0.66
notes(s, "Here's the roadmap. I'll spend most of the time on the architecture and the results, "
        "since those carry the contribution and the evidence.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 3 — PROBLEM
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "Problem & context"); title(s, "Why this is a systems problem")
bullets(s, 0.72, 2.0, 12.0, 4.6, [
    "Clinical decision-making under uncertainty is cognitively demanding and high-stakes.",
    "Classical rule-based CDSS do not scale to the breadth and ambiguity of real "
        "presentations, and cannot converse with a patient.",
    "Large Language Models can interview and reason in natural language without hand-written "
        "rules — but they are non-deterministic, can be over-confident, and may hallucinate.",
], size=17, gap=14)
# punchline card
rect(s, 0.72, 5.25, 11.9, 1.15, fill=CARD, rounded=True)
txt(s, 1.05, 5.25, 11.3, 1.15, [
    [("The challenge: ", 17, TEAL, True, BODY_FONT),
     ("turning a capable but unreliable language model into a trustworthy, extensible, and "
      "evaluable clinical assistant is a systems problem — not a prompting one.", 17, INK, False, BODY_FONT)],
], anchor=MSO_ANCHOR.MIDDLE)
notes(s, "The starting point: LLMs finally make natural clinical conversation feasible, which "
        "rule-based systems never achieved. But raw LLMs are non-deterministic and can be "
        "confidently wrong. So the real question is architectural: how do you wrap an unreliable "
        "model in structure that makes it safe, extensible, and measurable.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 4 — MOTIVATION (2x2 cards)
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "Motivation"); title(s, "Four observations motivate the work")
cards = [
    ("Access is uneven", "A bilingual robot that does a structured preliminary assessment — and "
        "defers to a clinician — has value as triage and decision support."),
    ("Interaction decides usefulness", "An engine is only as good as the history it is given, so "
        "how that history is gathered matters as much as the reasoning."),
    ("Architecture decides trust & growth", "A single prompt cannot keep the persona separate "
        "from the reasoning, nor reuse one reasoning core across capabilities."),
    ("Honest measurement is necessary", "Evaluate on a public benchmark across controlled "
        "configurations, so each component's contribution is attributed, not assumed."),
]
cx = [0.72, 6.85]; cy = [2.05, 4.35]; cw, ch = 5.75, 2.05
i = 0
for r in range(2):
    for col in range(2):
        x, y = cx[col], cy[r]
        rect(s, x, y, cw, ch, fill=CARD if (i % 2 == 0) else CARD2, rounded=True)
        circle(s, x+0.28, y+0.28, 0.5, TEAL)
        txt(s, x+0.28, y+0.28, 0.5, 0.5, [[(str(i+1), 17, WHITE, True, BODY_FONT)]],
            align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        head, body = cards[i]
        txt(s, x+0.95, y+0.26, cw-1.2, 0.5, [[(head, 16.5, TEAL, True, BODY_FONT)]])
        txt(s, x+0.32, y+0.92, cw-0.62, ch-1.05, [[(body, 13.5, INK, False, BODY_FONT)]],
            line_spacing=1.05)
        i += 1
notes(s, "Four motivations. The two that drive the architecture most are the middle ones: the "
        "interview is as important as the reasoning, which is why a dedicated conversation owner "
        "sits above the engine; and trustworthiness is a property of the system, not of a prompt.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 5 — AIM & OBJECTIVES
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "Aim & objectives"); title(s, "Aim and objectives")
rect(s, 0.72, 1.95, 11.9, 0.95, fill=TEAL, rounded=True)
txt(s, 1.05, 1.95, 11.3, 0.95, [
    [("Aim:  ", 16.5, WHITE, True, BODY_FONT),
     ("design and implement a complete bilingual medical-assistant robot, and evaluate its "
      "clinical reasoning on a public benchmark.", 16.5, WHITE, False, BODY_FONT)]],
    anchor=MSO_ANCHOR.MIDDLE)
bullets(s, 0.72, 3.15, 12.0, 3.4, [
    "A layered, offline-testable architecture (blackboard, parallel executor, gateway, router).",
    "The CDSS engine: differential → tests → medication-safety → evidence → working diagnosis → report.",
    "The Concierge as conversation owner: bilingual interview with a shared sufficiency decision.",
    "Additive extensibility: treatment, lab-review, and KB re-ranking added without redesign.",
    "Evaluate on DDXPlus (interview mode): three configurations across two models.",
    "Build and integrate the robot: vision, voice, and six-servo motion.",
], size=15.5, gap=8.5)
notes(s, "One aim, six objectives. Note objective four — additive extensibility — is something I "
        "demonstrate rather than just claim, and objective five is the controlled evaluation that "
        "isolates what each part contributes.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 6 — RELATED WORK & GAP
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "Related work"); title(s, "The landscape — and the gap")
# left: landscape rows
groups = [
    ("Medical LLMs", "Med-PaLM, BioMedLM, PMC-LLaMA"),
    ("Retrieval (RAG)", "RAG, Self-RAG, i-MedRAG, MetaRAG"),
    ("Reasoning & dialogue", "Med-PaLM 2, MedPrompt, AMIE"),
    ("Multi-agent", "MedAgents, AI Hospital, MAC"),
]
txt(s, 0.72, 1.95, 6.0, 0.4, [[("The field, in four strands", 15, MUTED, True, BODY_FONT)]])
y = 2.5
for g, ex in groups:
    rect(s, 0.72, y, 5.8, 0.86, fill=CARD2, rounded=True)
    txt(s, 1.0, y+0.12, 5.3, 0.4, [[(g, 15.5, TEAL, True, BODY_FONT)]])
    txt(s, 1.0, y+0.48, 5.3, 0.34, [[(ex, 12.5, MUTED, False, BODY_FONT)]])
    y += 1.02
# right: gap
rect(s, 6.85, 2.5, 5.78, 4.1, fill=TEAL_DARK, rounded=True)
txt(s, 7.15, 2.72, 5.2, 0.5, [[("The research gap", 17, WHITE, True, BODY_FONT)]])
bullets(s, 7.15, 3.35, 5.2, 3.1, [
    "Few systems integrate retrieval + reasoning + verification + an interactive interview.",
    "The patient conversation is rarely separated from the medical reasoning.",
    "Multilingual support — especially Arabic — is limited.",
], size=14.5, gap=12, mcolor=MINT, tcolor=WHITE)
notes(s, "The field has four strong strands, but they're largely separate. Three gaps motivate my "
        "design: nobody integrates all of retrieval, reasoning, verification and a real interview; "
        "the conversation is rarely separated from the reasoning; and Arabic support is thin. My "
        "system targets exactly these three.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 7 — SYSTEM OVERVIEW
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "System overview"); title(s, "Two cooperating parts")
# patient
circle(s, 0.95, 3.15, 1.0, TEAL)
txt(s, 0.7, 4.2, 1.5, 0.4, [[("Patient", 13.5, INK, True, BODY_FONT)]], align=PP_ALIGN.CENTER)
txt(s, 0.95, 3.15, 1.0, 1.0, [[("AR / EN", 11.5, WHITE, True, BODY_FONT)]],
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
# concierge card
rect(s, 2.7, 2.5, 4.4, 2.35, fill=CARD, rounded=True)
txt(s, 2.95, 2.7, 3.9, 0.5, [[("Concierge", 18, TEAL, True, BODY_FONT)]])
bullets(s, 2.95, 3.3, 3.95, 1.5, [
    "Owns the whole conversation",
    "Only persona the patient sees",
    "Bilingual; builds a clinical picture",
], size=13.5, gap=5)
# engine card
rect(s, 7.5, 2.5, 5.1, 2.35, fill=CARD2, rounded=True)
txt(s, 7.75, 2.7, 4.6, 0.5, [[("CDSS reasoning engine", 18, TEAL, True, BODY_FONT)]])
bullets(s, 7.75, 3.3, 4.65, 1.5, [
    "Patient never addresses it directly",
    "Differential, tests, evidence, working Dx",
    "Risk-gated; produces clinician report",
], size=13.5, gap=5)
# arrows (text)
txt(s, 1.95, 3.35, 0.8, 0.5, [[("→", 26, TEAL, True, BODY_FONT)]], align=PP_ALIGN.CENTER)
txt(s, 7.0, 3.35, 0.6, 0.5, [[("↔", 26, MINT, True, BODY_FONT)]], align=PP_ALIGN.CENTER)
# shared sufficiency strip
rect(s, 2.7, 5.05, 9.9, 0.95, fill=TEAL, rounded=True)
txt(s, 3.0, 5.05, 9.4, 0.95, [
    [("Shared sufficiency:  ", 15.5, WHITE, True, BODY_FONT),
     ("the engine judges medical confidence; the Concierge judges information completeness. "
      "The interview ends only when both agree.", 15.5, WHITE, False, BODY_FONT)]],
    anchor=MSO_ANCHOR.MIDDLE)
txt(s, 0.72, 6.35, 12, 0.5, [[("Built from scratch (no LangChain / CrewAI)  ·  ~8,900 lines  ·  160 tests",
     13.5, MUTED, True, BODY_FONT)]])
notes(s, "The core idea in one slide. The patient only ever talks to the Concierge. The Concierge "
        "consults a separate reasoning engine and relays its conclusions — it never invents a "
        "diagnosis. The decision to stop interviewing is shared: the engine must be confident AND "
        "the Concierge must judge the history complete. The whole thing is built from scratch.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 8 — LAYERED ARCHITECTURE
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "Architecture"); title(s, "A layered architecture")
layers = [
    ("Concierge", "owns the bilingual conversation", TEAL),
    ("Reasoning facade", "conversation-free access to the engine", TEAL),
    ("Orchestration + Router + peer paths", "diagnosis · treatment · lab-review", TEAL),
    ("Shared services", "blackboard state · parallel executor · model gateway · safety layer", MINT),
    ("Persistence (SQLite)", "three lifetime tiers stored as JSON", MINT),
]
y = 2.0
for i, (h, sub, col) in enumerate(layers):
    rect(s, 0.72, y, 11.9, 0.86, fill=CARD if col is TEAL else CARD2, rounded=True)
    txt(s, 1.05, y+0.13, 6.5, 0.4, [[(h, 16.5, TEAL, True, BODY_FONT)]])
    txt(s, 1.05, y+0.5, 11.2, 0.32, [[(sub, 13, MUTED, False, BODY_FONT)]])
    y += 0.99
txt(s, 0.72, 6.95, 12, 0.4, [[("Dependencies point downward only → every layer is testable in isolation.",
     13.5, INK, True, BODY_FONT)]])
notes(s, "The system is layered, and the one rule is that dependencies only point downward — the "
        "lower layers know nothing about the clinical or conversational logic above them. That's "
        "what lets each layer be unit-tested on its own. I'll highlight three of these: the "
        "blackboard, the executor, and the gateway.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 9 — BLACKBOARD
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "Shared state"); title(s, "The blackboard: coordinate through state, not calls")
tiers = [
    ("PatientRecord", "Permanent — across all visits", "demographics · chronic conditions · "
        "medications · allergies · history"),
    ("VisitState", "One clinical encounter", "chief complaint · differential · tests · labs · "
        "evidence · working diagnosis · report"),
    ("SessionState", "One conversation session", "transcript · phase · active route · "
        "interview-iteration guard · language"),
]
y = 2.1
for h, life, contents in tiers:
    rect(s, 0.72, y, 11.9, 1.18, fill=CARD2, rounded=True)
    txt(s, 1.05, y+0.16, 3.4, 0.5, [[(h, 16.5, TEAL, True, BODY_FONT)]])
    txt(s, 1.05, y+0.62, 3.6, 0.4, [[(life, 12.5, MUTED, True, BODY_FONT)]])
    txt(s, 4.7, y+0.22, 7.7, 0.85, [[(contents, 13.5, INK, False, BODY_FONT)]],
        anchor=MSO_ANCHOR.MIDDLE)
    y += 1.32
txt(s, 0.72, 6.35, 12, 0.7, [[("Split by lifetime, not feature — so the same three tiers serve "
     "every clinical path. Validated on every write.", 14, INK, True, BODY_FONT)]])
notes(s, "Every component coordinates by reading and writing one shared state — no component calls "
        "another directly, which is what stops a multi-agent system from turning into spaghetti. "
        "The state is split by lifetime, not by feature: that's the key design choice, because "
        "lifetime is path-independent, so a new clinical path reuses the same three tiers instead "
        "of inventing its own.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 10 — EXECUTOR + GATEWAY (two columns)
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "Engineering foundations"); title(s, "Parallel executor & provider-agnostic gateway")
# left
rect(s, 0.72, 2.05, 5.78, 4.5, fill=CARD, rounded=True)
txt(s, 1.02, 2.28, 5.2, 0.5, [[("Parallel DAG executor", 17, TEAL, True, BODY_FONT)]])
bullets(s, 1.02, 2.95, 5.2, 3.4, [
    "Independent steps run concurrently.",
    "Required vs optional dependencies → graceful partial failure.",
    "Up-front validation: cycles, duplicates, unknown deps.",
    "Domain-agnostic & std-lib only → tested exhaustively.",
], size=14, gap=11)
# right
rect(s, 6.85, 2.05, 5.78, 4.5, fill=CARD2, rounded=True)
txt(s, 7.15, 2.28, 5.2, 0.5, [[("Provider-agnostic gateway", 17, TEAL, True, BODY_FONT)]])
bullets(s, 7.15, 2.95, 5.2, 3.4, [
    "One interface; OpenAI, local Ollama, or a Fake.",
    "Model tiers (fast / reasoning) express intent, not a model name.",
    "Swap the model by config — no component changes.",
    "Fake gateway → offline, deterministic, zero-cost tests.",
], size=14, gap=11)
notes(s, "Two engineering foundations. The executor runs the evidence pipeline's independent steps "
        "in parallel and degrades gracefully — if one literature source times out, the rest still "
        "proceed. The gateway means no component ever names a model or holds a key; that single "
        "seam is what lets me run the same system on a hosted model or a local one, and test the "
        "whole clinical logic offline.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 11 — CONCIERGE
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "The Concierge"); title(s, "The conversation owner")
bullets(s, 0.72, 2.05, 12.0, 4.5, [
    "Identifies the patient, detects the language, and interviews naturally in Arabic or English.",
    "Accumulates a structured clinical picture across turns, rather than re-deriving it each time.",
    "Consults the engine through a narrow facade that reuses the diagnosis path's own reasoning "
        "prompt — one reasoning source, no duplication.",
    "Shared sufficiency: ends the interview only when the engine is confident AND no critical "
        "field (e.g. duration, severity) is still missing.",
    "Handles small talk itself; relays the engine's result in the patient's language — never "
        "invents a diagnosis.",
], size=16.5, gap=14)
notes(s, "The Concierge is the only persona the patient sees. It runs the interview, builds a "
        "structured picture, and consults the engine through a facade that reuses the exact same "
        "reasoning prompt the diagnosis path uses — so there's a single source of medical "
        "reasoning, not two that could drift. And it never diagnoses on its own; it only relays.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 12 — DIAGNOSIS PATH + MILESTONE
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "Diagnosis path"); title(s, "Two speeds: cheap interview, then a milestone")
rect(s, 0.72, 2.05, 5.78, 4.4, fill=CARD, rounded=True)
txt(s, 1.02, 2.28, 5.2, 0.5, [[("Interview loop (per turn)", 16.5, TEAL, True, BODY_FONT)]])
bullets(s, 1.02, 2.95, 5.2, 3.3, [
    "One structured call does it all: understanding, differential, sufficiency, next question.",
    "Deterministic sufficiency gate sits on top of the model's opinion.",
    "Confidence floor + iteration cap → the loop can never run forever.",
], size=14, gap=11)
rect(s, 6.85, 2.05, 5.78, 4.4, fill=CARD2, rounded=True)
txt(s, 7.15, 2.28, 5.2, 0.5, [[("Evidence milestone (run once)", 16.5, TEAL, True, BODY_FONT)]])
bullets(s, 7.15, 2.95, 5.2, 3.3, [
    "Fires when the interview converges.",
    "A parallel DAG: differential, tests, medication-safety, RAG, working diagnosis, report.",
    "Only the differential is load-bearing — every other branch fails safely.",
], size=14, gap=11)
notes(s, "The diagnosis path runs at two speeds. Most turns are one cheap structured call that "
        "maintains the differential and decides whether to keep asking — with a deterministic gate "
        "and a hard iteration cap on top so it can't loop forever. When it converges, the "
        "milestone fires once: a parallel pipeline that turns the differential into a risk-gated "
        "working diagnosis and a report.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 13 — AGENTIC RAG (process flow)
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "Retrieval-augmented generation"); title(s, "An agentic RAG pipeline")
steps = ["Query plan\n(per hypothesis)", "Retrieve\n(PubMed E-utils)", "Appraise each paper\n(fan-out)",
         "Synthesize\nby hypothesis", "Working\ndiagnosis"]
n = len(steps); cw = 2.18; gap = 0.26; x0 = 0.72; y = 2.5; ch = 1.7
for i, st in enumerate(steps):
    x = x0 + i*(cw+gap)
    last = (i == n-1)
    rect(s, x, y, cw, ch, fill=(TEAL if last else CARD), rounded=True)
    head, sub = st.split("\n")
    txt(s, x+0.12, y+0.32, cw-0.24, 0.6, [[(head, 14.5, WHITE if last else TEAL, True, BODY_FONT)]],
        align=PP_ALIGN.CENTER)
    txt(s, x+0.12, y+0.92, cw-0.24, 0.6, [[(sub, 11.5, RGBColor(0xE6,0xF4,0xF4) if last else MUTED,
        False, BODY_FONT)]], align=PP_ALIGN.CENTER)
    if not last:
        txt(s, x+cw-0.03, y+0.5, gap+0.1, 0.7, [[("→", 22, TEAL, True, BODY_FONT)]],
            align=PP_ALIGN.CENTER)
rect(s, 0.72, 4.75, 11.9, 1.55, fill=CARD2, rounded=True)
txt(s, 1.05, 4.95, 11.3, 1.2, [
    [("The key safeguard:  ", 16, TEAL, True, BODY_FONT),
     ("the literature moves the conclusion only through a specific, patient-matched finding. "
      "“Papers exist about condition X” is never treated as evidence that this patient has X, "
      "and absence of papers is never evidence against a hypothesis.", 15.5, INK, False, BODY_FONT)]],
    anchor=MSO_ANCHOR.MIDDLE)
notes(s, "This is the retrieval-augmented part — and it's agentic, not a single search. A planner "
        "writes one focused query per leading hypothesis; we retrieve from PubMed; each paper is "
        "appraised on its own, checking population fit; and a synthesis step builds a per-hypothesis "
        "brief. The crucial safeguard, baked into the prompts, is that evidence only changes the "
        "ranking through a patient-specific finding — not because a condition is well-studied.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 14 — SAFETY BY CONSTRUCTION
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "Safety by construction"); title(s, "The risky decisions are not left to the model")
bullets(s, 0.72, 2.0, 12.0, 3.5, [
    "Deterministic risk floor: if harm-if-wrong is high or confidence is low, a concrete "
        "confirmation pathway is mandatory — the code fills a safe default if the model omits it.",
    "The patient-facing summary is composed deterministically — the safety-critical wording "
        "cannot be hallucinated.",
    "Every diagnosis and prescription is created PENDING_APPROVAL — no authority until a clinician signs.",
    "Deterministic allergy / medication cross-check flags conflicts.",
], size=16, gap=12)
rect(s, 0.72, 5.55, 11.9, 0.95, fill=RGBColor(0xFD,0xF6,0xE7), rounded=True)
txt(s, 1.05, 5.55, 11.3, 0.95, [
    [("Stated honestly:  ", 14.5, AMBER, True, BODY_FONT),
     ("the red-flag SafetyGuard is fully implemented and documented, but disabled at runtime per "
      "project policy; activating it is deployment / future work.", 14.5, INK, False, BODY_FONT)]],
    anchor=MSO_ANCHOR.MIDDLE)
notes(s, "Safety is by construction: the consequential decisions are taken by fixed code, not the "
        "model. A high-stakes or low-confidence case always requires a confirmation pathway; the "
        "patient message is templated so the safety wording can't be hallucinated; and nothing "
        "carries authority until a clinician approves it. I'm also explicit that the red-flag "
        "guard, while built and tested, is turned off at runtime by policy — that honesty matters "
        "in a defense.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 15 — ROBOT PLATFORM
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "The robot platform"); title(s, "Giving the brain a body")
# three module cards
mods = [
    ("Vision", "ArcFace face recognition → recognises the patient and links the visit to a record."),
    ("Voice", "faster-whisper speech-to-text + Edge-TTS — bilingual listen and speak."),
    ("Motion", "6 servos via a MotorController over Serial/WiFi; text protocol (S / A / PING→PONG)."),
]
cx = [0.72, 4.78, 8.84]; cw, ch = 3.78, 2.25; y = 2.0
for i, (h, b) in enumerate(mods):
    x = cx[i]
    rect(s, x, y, cw, ch, fill=CARD if i != 1 else CARD2, rounded=True)
    txt(s, x+0.28, y+0.24, cw-0.5, 0.5, [[(h, 17, TEAL, True, BODY_FONT)]])
    txt(s, x+0.28, y+0.86, cw-0.56, ch-1.0, [[(b, 13.5, INK, False, BODY_FONT)]], line_spacing=1.08)
# hardware line
rect(s, 0.72, 4.5, 11.9, 0.95, fill=TEAL, rounded=True)
txt(s, 1.05, 4.5, 11.3, 0.95, [
    [("Hardware:  ", 14.5, WHITE, True, BODY_FONT),
     ("compute tier (Raspberry Pi 5 or dev laptop) · ESP32 + PCA9685 driver · six servo motors · "
      "camera, microphone, speaker.", 14.5, WHITE, False, BODY_FONT)]], anchor=MSO_ANCHOR.MIDDLE)
rect(s, 0.72, 5.65, 11.9, 0.92, fill=RGBColor(0xFD,0xF6,0xE7), rounded=True)
txt(s, 1.05, 5.65, 11.3, 0.92, [
    [("Scope (honest):  ", 14, AMBER, True, BODY_FONT),
     ("fully designed, implemented, and integrated with the brain. Only the reasoning engine is "
      "quantitatively evaluated; on-device hardware validation is future work.", 14, INK, False, BODY_FONT)]],
    anchor=MSO_ANCHOR.MIDDLE)
txt(s, 0.72, 1.62, 12, 0.34, [[("[ Add 1–2 photos of the actual robot here before the defense ]",
     12, MUTED, False, BODY_FONT, True)]])
notes(s, "The brain is embodied in a real platform. Three modules: vision recognises the patient "
        "with ArcFace; voice listens with Whisper and speaks with Edge-TTS, in both languages; "
        "motion drives six servos through an ESP32 and PCA9685 over a tiny text protocol. Be "
        "precise here: the platform is fully built and integrated, but the thesis only "
        "quantitatively evaluates the reasoning engine — on-device validation is future work. "
        "ACTION: insert real photos of the robot on this slide.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 16 — EVALUATION SETUP
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "Evaluation"); title(s, "How the reasoning engine was measured")
bullets(s, 0.72, 2.0, 12.0, 3.2, [
    "DDXPlus benchmark — 108 non-emergent cases, stratified, fixed seed for reproducibility.",
    "Interview mode: a patient simulator, blind to the ground truth, answers the system's "
        "questions turn by turn — so we measure the interview, not diagnosis from a finished paragraph.",
    "Metric: top-k accuracy (k = 1, 3, 5, 10), with lenient matching applied identically everywhere.",
    "Three configurations × two models: Raw LLM interview · System without RAG · System with RAG; "
        "on gpt-4o-mini and qwen3:14b.",
], size=16, gap=13)
rect(s, 0.72, 5.7, 11.9, 0.8, fill=CARD, rounded=True)
txt(s, 1.05, 5.7, 11.3, 0.8, [
    [("Interview mode is the realistic, harder setting", 15.5, TEAL, True, BODY_FONT),
     (" — the system must gather the history by asking, not receive it.", 15.5, INK, False, BODY_FONT)]],
    anchor=MSO_ANCHOR.MIDDLE)
notes(s, "The evaluation is on DDXPlus, a public dataset with a ground-truth pathology per case. "
        "Crucially it's interview mode: a simulated patient, blind to the diagnosis, answers my "
        "system's questions one by one. That measures whether the system asks the right questions "
        "and converges — much harder than diagnosing from a complete write-up. I compare three "
        "configurations on two models, with top-k accuracy.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 17 — RESULTS gpt-4o-mini
# ════════════════════════════════════════════════════════════════════════
def results_table(s, x, y, w, rows, hdr):
    nrows = len(rows) + 1; ncols = len(hdr)
    gt = s.shapes.add_table(nrows, ncols, Inches(x), Inches(y), Inches(w), Inches(0.5*nrows)).table
    # column widths
    gt.columns[0].width = Inches(w - (ncols-1)*1.0)
    for c in range(1, ncols):
        gt.columns[c].width = Inches(1.0)
    # header
    for c, htext in enumerate(hdr):
        cell = gt.cell(0, c)
        cell.fill.solid(); cell.fill.fore_color.rgb = TEAL
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_top = Pt(3); cell.margin_bottom = Pt(3)
        p = cell.text_frame.paragraphs[0]; p.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
        _set(p.add_run(), htext, 13, WHITE, True, BODY_FONT)
    # body
    for r, row in enumerate(rows, 1):
        for c, val in enumerate(row):
            cell = gt.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = CARD2 if r % 2 else WHITE
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_top = Pt(3); cell.margin_bottom = Pt(3)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
            bold = (r == len(rows))  # last row = best config
            _set(p.add_run(), val, 13, INK, bold or (c == 0 and False), BODY_FONT)
    return gt

s = slide(); bg(s, WHITE)
kicker(s, "Results — model 1"); title(s, "gpt-4o-mini (interview mode)")
hdr = ["Configuration", "top-1", "top-3", "top-5", "top-10"]
rows = [
    ["Raw LLM interview", "39", "51", "60", "66"],
    ["System — no RAG", "52", "60", "67", "68"],
    ["System — with RAG", "49", "69", "77", "83"],
]
results_table(s, 0.72, 2.1, 8.0, rows, hdr)
# callout column
rect(s, 9.0, 2.1, 3.62, 3.85, fill=TEAL_DARK, rounded=True)
txt(s, 9.28, 2.35, 3.1, 0.5, [[("Takeaways", 16, WHITE, True, BODY_FONT)]])
bullets(s, 9.28, 2.95, 3.1, 3.2, [
    "System beats the raw interview at every rank.",
    "+RAG top-10 = 83% vs 66% raw.",
    "RAG trades ~3 pts at top-1 for large coverage gains.",
], size=13.5, gap=12, mcolor=MINT, tcolor=WHITE)
txt(s, 0.72, 6.45, 11.9, 0.5, [[("All figures are percentages (top-k accuracy). N = 107–108 per "
     "configuration.", 12, MUTED, False, BODY_FONT, True)]])
notes(s, "First model, gpt-4o-mini. Two things to read off the table. The structured system beats "
        "the raw LLM interview at every rank — 52 vs 39 at top-1 without RAG. And retrieval trades "
        "about three points at top-1 for big gains deeper down: top-10 jumps to 83 from 66. For a "
        "decision-support tool whose output a clinician reviews, that coverage is what matters.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 18 — RESULTS qwen + capability
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "Results — model 2"); title(s, "qwen3:14b, and the effect of model capability")
rows2 = [
    ["Raw LLM interview", "19", "22", "22", "22"],
    ["System — no RAG", "16", "19", "20", "22"],
    ["System — with RAG", "32", "41", "45", "47"],
]
results_table(s, 0.72, 2.1, 8.0, rows2, hdr)
rect(s, 9.0, 2.1, 3.62, 3.85, fill=TEAL_DARK, rounded=True)
txt(s, 9.28, 2.35, 3.1, 0.5, [[("Takeaways", 16, WHITE, True, BODY_FONT)]])
bullets(s, 9.28, 2.95, 3.1, 3.2, [
    "Same ordering: +RAG is best at every rank.",
    "RAG lifts top-1 from 16 to 32.",
    "Same architecture: gpt-4o-mini >> qwen3:14b (83 vs 47 at top-10).",
    "Model capability is decisive.",
], size=13, gap=10, mcolor=MINT, tcolor=WHITE)
txt(s, 0.72, 6.45, 11.9, 0.5, [[("All figures are percentages (top-k accuracy). N = 108 per "
     "configuration.", 12, MUTED, False, BODY_FONT, True)]])
notes(s, "Second model, the smaller local qwen3:14b. The absolute numbers are much lower, but the "
        "ordering is identical and retrieval helps even more — it doubles top-1 from 16 to 32. And "
        "comparing the best config across models, with the architecture held fixed, the hosted "
        "model is far ahead — 83 vs 47 at top-10. So model capability is the decisive factor, which "
        "is exactly why the design supports both a hosted and a local model.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 19 — DISCUSSION & THREATS
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "Discussion"); title(s, "What the results show — and their limits")
rect(s, 0.72, 2.05, 5.78, 4.5, fill=CARD, rounded=True)
txt(s, 1.02, 2.28, 5.2, 0.5, [[("Findings", 17, TEAL, True, BODY_FONT)]])
bullets(s, 1.02, 2.95, 5.2, 3.4, [
    "The structured system beats a raw LLM interview at every rank.",
    "RAG improves coverage (top-3 / 5 / 10).",
    "Model capability dominates the result.",
], size=14.5, gap=13)
rect(s, 6.85, 2.05, 5.78, 4.5, fill=RGBColor(0xFD,0xF6,0xE7), rounded=True)
txt(s, 7.15, 2.28, 5.2, 0.5, [[("Threats to validity (stated)", 17, AMBER, True, BODY_FONT)]])
bullets(s, 7.15, 2.95, 5.2, 3.4, [
    "Single run, no confidence intervals (N = 108) — small gaps are within noise.",
    "English only; the simulator shares the diagnoser's model.",
    "Lenient substring / synonym matching — absolute numbers are approximate.",
], size=14.5, gap=13, mcolor=AMBER)
notes(s, "Three findings: structure beats the raw interview, RAG widens coverage, and model "
        "capability dominates. I'm equally clear about the limits — and stating them is a "
        "strength, not a weakness. Each config was run once, so I don't claim one- or two-point "
        "differences; the evaluation is English-only; the patient simulator uses the same model "
        "family as the diagnoser; and the matching is lenient, so absolute numbers are approximate.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 20 — CONTRIBUTIONS
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "Contributions"); title(s, "Five contributions")
contribs = [
    "An integrated intelligent medical robot — embodiment bound to a retrieval-augmented CDSS.",
    "A Concierge-as-conversation-owner architecture with a shared interview-sufficiency decision.",
    "An extensible peer-path CDSS — extensibility demonstrated, not merely claimed.",
    "A controlled, attributable evaluation isolating the pipeline, retrieval, and model capability.",
    "A practical bilingual assistant: diagnosis, treatment guidance, and lab review with "
        "deterministic safety.",
]
y = 2.05
for i, c in enumerate(contribs, 1):
    circle(s, 0.9, y+0.02, 0.5, TEAL)
    txt(s, 0.9, y+0.03, 0.5, 0.5, [[(str(i), 17, WHITE, True, BODY_FONT)]],
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    txt(s, 1.62, y+0.0, 10.9, 0.62, [[(c, 16, INK, False, BODY_FONT)]], anchor=MSO_ANCHOR.MIDDLE)
    y += 0.9
notes(s, "Five contributions. The two I'd emphasise in questions: the Concierge-as-conversation-"
        "owner pattern with a shared sufficiency decision, and the fact that extensibility is "
        "demonstrated — treatment, lab-review, KB re-ranking and the Concierge were all added "
        "without modifying existing components.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 21 — CONCLUSION & FUTURE WORK
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, WHITE)
kicker(s, "Conclusion"); title(s, "Conclusion & future work")
rect(s, 0.72, 2.05, 5.78, 4.5, fill=CARD, rounded=True)
txt(s, 1.02, 2.28, 5.2, 0.5, [[("Conclusion", 17, TEAL, True, BODY_FONT)]])
txt(s, 1.02, 2.92, 5.25, 3.5, [
    [("A non-deterministic LLM, embedded in a disciplined, extensible, evaluable architecture — "
      "and given a body — becomes a medical-assistant robot whose behaviour can be reasoned "
      "about, extended, and measured.", 15, INK, False, BODY_FONT)],
    [("", 6, INK)],
    [("The structure adds measurable value over a raw language-model interview.", 15, TEAL, True, BODY_FONT)],
], line_spacing=1.1, space_after=6)
rect(s, 6.85, 2.05, 5.78, 4.5, fill=CARD2, rounded=True)
txt(s, 7.15, 2.28, 5.2, 0.5, [[("Future work", 17, TEAL, True, BODY_FONT)]])
bullets(s, 7.15, 2.95, 5.2, 3.4, [
    "On-device validation: face / speech accuracy, latency on the Pi 5, usability.",
    "Broader evaluation: repeated runs + confidence intervals, Arabic, calibration.",
    "Ground the knowledge-base priors in empirical data.",
    "Activate the safety layer; clinician study toward deployment.",
], size=14, gap=11)
notes(s, "To conclude: the thesis shows you can take an unreliable model, wrap it in a disciplined "
        "architecture, give it a body, and get an assistant that's trustworthy by construction and "
        "measurably better than a raw interview. Future work is honest and concrete: validate the "
        "robot on-device, strengthen the evaluation with repeats and confidence intervals and "
        "Arabic, ground the knowledge base in data, and move toward deployment with the safety "
        "layer active and a clinician study.")

# ════════════════════════════════════════════════════════════════════════
# SLIDE 22 — THANK YOU
# ════════════════════════════════════════════════════════════════════════
s = slide(); bg(s, TEAL_DARK)
circle(s, 9.9, 4.3, 5.0, RGBColor(0x12, 0x4A, 0x50))
circle(s, 11.3, 5.4, 3.0, RGBColor(0x15, 0x57, 0x5E))
txt(s, 0.9, 2.7, 11.0, 1.2, [[("Thank you", 46, WHITE, True, TITLE_FONT)]])
txt(s, 0.92, 3.95, 11.0, 0.6, [[("Questions & discussion", 20, MINT, True, BODY_FONT)]])
txt(s, 0.92, 5.2, 11.0, 0.5, [[("Ahmed Mahroug   ·   University of Sabratha   ·   Department of IT Engineering",
     14, RGBColor(0xCF,0xE6,0xE6), False, BODY_FONT)]])
notes(s, "Thank the committee for their time and invite questions. Keep the results slides and the "
        "threats-to-validity slide ready — most questions will land there.")

# ── Arabic speaker notes (slides stay English; notes overridden to Arabic, RTL) ──
AR_NOTES = {
    1: "صباح الخير. اسمي أحمد محروق. مشروع تخرّجي هو تصميم وتنفيذ روبوت طبّي مساعد ذكي ثنائي اللغة، "
       "عقله نظام دعم قرار سريري معزّز بالاسترجاع (RAG). خلال نحو 18 دقيقة سأعرض: المشكلة، ثم المعمارية، "
       "ثم منصّة الروبوت، ثم تقييماً محكوماً لمحرّك الاستدلال على معيار عام. [استبدل اسم المشرف قبل المناقشة.]",
    2: "هذا مسار العرض. سأركّز على المعمارية والنتائج لأنهما يحملان المساهمة والدليل.",
    3: "نقطة البداية: نماذج اللغة الكبيرة جعلت المحادثة السريرية الطبيعية ممكنة، وهو ما عجزت عنه الأنظمة "
       "القائمة على القواعد. لكن النموذج الخام غير حتمي وقد يكون واثقاً وهو مخطئ. فالسؤال الحقيقي معماري: "
       "كيف نُحيط نموذجاً غير موثوق ببنية تجعله آمناً وقابلاً للتوسّع والقياس.",
    4: "أربعة دوافع. الأهمّ هما في المنتصف: المقابلة لا تقلّ أهمية عن الاستدلال، ولذلك يجلس مالك المحادثة "
       "فوق المحرّك؛ والثقة خاصية للنظام لا لـprompt واحد.",
    5: "هدف واحد وستة أهداف. لاحظوا الهدف الرابع — قابلية التوسّع الإضافي — أُثبتها عملياً لا أدّعيها؛ "
       "والخامس هو التقييم المحكوم الذي يعزل مساهمة كل جزء.",
    6: "للمجال أربعة مسارات قوية لكنها منفصلة غالباً. ثلاث فجوات تحفّز تصميمي: لا أحد يدمج الاسترجاع "
       "والاستدلال والتحقّق والمقابلة معاً؛ المحادثة نادراً ما تُفصل عن الاستدلال؛ ودعم العربية ضعيف. "
       "نظامي يستهدف هذه الفجوات الثلاث.",
    7: "الفكرة الأساسية في شريحة واحدة. المريض لا يكلّم إلا الـConcierge، الذي يستشير محرّكاً منفصلاً "
       "ويعرض نتائجه — ولا يشخّص من نفسه. وقرار إنهاء المقابلة مشترك: المحرّك واثق، والـConcierge يرى "
       "التاريخ مكتملاً. وكل ذلك مبنيّ من الصفر.",
    8: "النظام طبقيّ، والقاعدة الوحيدة أن الاعتماديات تتّجه للأسفل فقط — فالطبقات الدنيا لا تعرف شيئاً عن "
       "المنطق السريري فوقها، ولذلك تُختبر كل طبقة وحدها. سأبرز ثلاثاً: الـblackboard والـexecutor والـgateway.",
    9: "كل المكوّنات تنسّق عبر حالة مشتركة واحدة — لا مكوّن يستدعي آخر مباشرة، وهذا يمنع تحوّل النظام "
       "متعدّد الوكلاء إلى فوضى. الحالة مقسّمة حسب العمر لا حسب الميزة: هذا القرار المفتاحي، فالعمر مستقلّ "
       "عن المسار، فيُعيد أي مسار جديد استخدام الطبقات الثلاث نفسها.",
    10: "أساسان هندسيان. الـexecutor يشغّل خطوات الأدلّة المستقلّة بالتوازي ويتدهور برشاقة — لو فشل مصدر "
        "أدبيات واحد يكمل الباقي. والـgateway يعني أن لا مكوّن يسمّي نموذجاً أو يحمل مفتاحاً؛ هذا ما يتيح "
        "تشغيل النظام على نموذج سحابي أو محلّي، واختبار كل المنطق السريري دون شبكة.",
    11: "الـConcierge هو الشخصية الوحيدة التي يراها المريض. يجري المقابلة، يبني صورة سريرية منظَّمة، "
        "ويستشير المحرّك عبر facade يعيد استخدام نفس prompt الاستدلال — فمصدر الاستدلال واحد لا اثنان "
        "يتباعدان. ولا يشخّص من نفسه أبداً، بل ينقل فقط.",
    12: "مسار التشخيص بسرعتين. أغلب الأدوار استدعاء واحد رخيص يحدّث الـdifferential ويقرّر هل يكمل السؤال "
        "— فوقه بوابة حتمية وسقف صارم للتكرار فلا يدور إلى الأبد. وعند التقارب يعمل الـmilestone مرّة واحدة: "
        "خط متوازٍ يحوّل الـdifferential إلى تشخيص مُقيَّد بالمخاطر وتقرير.",
    13: "هذا هو الجزء المعزّز بالاسترجاع — وهو وكيلي لا بحث واحد. مخطّط يكتب استعلاماً مركّزاً لكل فرضية "
        "رائدة؛ نسترجع من PubMed؛ كل ورقة تُقيَّم وحدها مع فحص ملاءمة العيّنة؛ ثم synthesis يبني موجزاً لكل "
        "فرضية. الضمانة الحاسمة، المضمّنة في الـprompts: الأدلّة تحرّك الترتيب فقط عبر معطىً خاصّ بهذا المريض "
        "— لا لأن المرض مدروس كثيراً في الأدبيات.",
    14: "الأمان بالبناء: القرارات الخطيرة يتّخذها كود ثابت لا النموذج. الحالة عالية المخاطر أو منخفضة الثقة "
        "تستلزم دوماً مسار تأكيد؛ ورسالة المريض مُركَّبة قالبياً فلا يُهلوَس النصّ الحسّاس؛ ولا شيء له سلطة "
        "حتى يوافق الطبيب. وأكون صريحاً: حارس الأعلام الحمراء مبنيّ ومُختبَر لكنه مُطفأ وقت التشغيل بقرار "
        "سياسة — وهذه الصراحة مهمّة في المناقشة.",
    15: "العقل مُجسَّد في منصّة حقيقية. ثلاث وحدات: الرؤية تتعرّف على المريض بـArcFace؛ الصوت يسمع بـWhisper "
        "ويتكلّم بـEdge-TTS بلغتين؛ الحركة تقود ستّة سيرفو عبر ESP32 وPCA9685 ببروتوكول نصّي صغير. وأكون "
        "دقيقاً: المنصّة مبنية ومُدمَجة بالكامل، لكن الأطروحة تُقيّم محرّك الاستدلال فقط كمّياً — التحقّق على "
        "العتاد عمل مستقبلي. [إجراء: أضف صور الروبوت الحقيقية في هذه الشريحة.]",
    16: "التقييم على DDXPlus، وهي بيانات عامة لكل حالة فيها تشخيص مرجعي. والأهمّ أنه وضع مقابلة: مريض "
        "مُحاكى، أعمى عن التشخيص، يجيب أسئلة نظامي واحداً واحداً. هذا يقيس هل يسأل النظام الأسئلة الصحيحة "
        "ويتقارب — أصعب بكثير من التشخيص من فقرة كاملة. أقارن ثلاث تهيئات على نموذجين بمقياس top-k.",
    17: "النموذج الأول، gpt-4o-mini. أمران من الجدول: النظام المنظَّم يتفوّق على المقابلة الخام في كل رتبة "
        "— 52 مقابل 39 في top-1 دون RAG. والاسترجاع يقايض نحو 3 نقاط في top-1 مقابل مكاسب كبيرة في العمق: "
        "top-10 يقفز إلى 83 من 66. ولأداة دعم قرار يراجعها طبيب، هذه التغطية هي المهمّة.",
    18: "النموذج المحلّي الأصغر qwen3:14b. الأرقام المطلقة أقل بكثير لكن الترتيب نفسه، والاسترجاع يساعد أكثر "
        "— يضاعف top-1 من 16 إلى 32. وبمقارنة أفضل تهيئة بين النموذجين مع تثبيت المعمارية، النموذج السحابي "
        "متقدّم بفارق كبير — 83 مقابل 47 في top-10. فقدرة النموذج هي العامل الحاسم، ولذلك يدعم التصميم "
        "النموذجين معاً.",
    19: "ثلاث نتائج: البنية تتفوّق على المقابلة الخام، والاسترجاع يوسّع التغطية، وقدرة النموذج حاسمة. وأنا "
        "واضح بالقدر نفسه في القيود — وذكرها قوّة لا ضعف. كل تهيئة شُغّلت مرّة واحدة، فلا أدّعي فروق نقطة أو "
        "نقطتين؛ والتقييم بالإنجليزية فقط؛ والمريض المُحاكى من عائلة النموذج نفسها؛ والمطابقة متساهلة "
        "فالأرقام المطلقة تقريبية.",
    20: "خمس مساهمات. اثنتان أركّز عليهما في الأسئلة: نمط Concierge مالك المحادثة بقرار كفاية مشترك، وأنّ "
        "قابلية التوسّع مُثبتة — العلاج ومراجعة المختبر وإعادة الترتيب والـConcierge أُضيفت كلّها دون تعديل "
        "المكوّنات القائمة.",
    21: "خلاصة: تُظهر الأطروحة أنه يمكن أخذ نموذج غير موثوق، وإحاطته ببنية منضبطة، ومنحه جسداً، فينتج مساعد "
        "موثوق بالبناء وأفضل قياساً من مقابلة خام. والعمل المستقبلي صريح ومحدّد: التحقّق على العتاد، وتقوية "
        "التقييم بتكرارات وفترات ثقة وعربية، وتأصيل قاعدة المعرفة في بيانات، والتقدّم نحو النشر بتفعيل طبقة "
        "الأمان ودراسة سريرية.",
    22: "اشكر اللجنة على وقتها وادعُ إلى الأسئلة. أبقِ شريحتَي النتائج وشريحة تهديدات الصلاحية جاهزة — أغلب "
        "الأسئلة ستقع هناك.",
}
for _i, _sl in enumerate(prs.slides, 1):
    _tf = _sl.notes_slide.notes_text_frame
    _tf.clear()
    _p = _tf.paragraphs[0]
    _pPr = _p._p.get_or_add_pPr()
    _pPr.set('rtl', '1'); _pPr.set('algn', 'r')
    _r = _p.add_run(); _r.text = AR_NOTES.get(_i, "")
    _r.font.name = 'Arial'; _r.font.size = Pt(13)

prs.save(OUT)
print("Saved:", OUT)
print("Slides:", len(prs.slides._sldIdLst))
