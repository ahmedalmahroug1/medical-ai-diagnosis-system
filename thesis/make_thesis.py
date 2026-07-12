# -*- coding: utf-8 -*-
"""
thesis/make_thesis.py
---------------------
Assemble the full thesis into one .docx: front matter (title page, an auto Table of Contents
field, and Lists of Figures and Tables) followed by Chapters 1-7 merged with docxcompose, which
preserves each chapter's auto-numbering and embedded images. Run after the chapter docx files
have been built. Output: thesis/Thesis_Full.docx
"""
from __future__ import annotations
import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_BREAK
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docxcompose.composer import Composer

from _references import ALL_REFERENCES
from _thesis_ar import _rtl_para, _rtl_run

THESIS_TITLE = ("Design and Implementation of an Intelligent Medical Robot with a "
                "Retrieval-Augmented Clinical Decision Support System")

HERE = os.path.dirname(os.path.abspath(__file__))
BODY, HEAD = "Calibri", "Cambria"

CHAPTERS = [
    "Chapter_1_Introduction.docx",
    "Chapter_2_Literature_Review.docx",
    "Chapter_3_System_Design.docx",
    "Chapter_4_Implementation.docx",
    "Chapter_5_Robot.docx",
    "Chapter_6_Results.docx",
    "Chapter_7_Conclusion.docx",
]

FIGURES = [
    ("1-1", "High-level overview of the intelligent medical robot."),
    ("2-1", "Evolution of LLM customization techniques."),
    ("2-2", "General architecture of Retrieval-Augmented Generation."),
    ("2-3", "Evolution of medical RAG systems."),
    ("2-4", "Conversational diagnostic process (iterative loop)."),
    ("2-5", "Single-agent versus multi-agent architectures."),
    ("3-1", "Layered architecture of the proposed system."),
    ("3-2", "The three blackboard tiers, bundled per turn as the ConsultationState."),
    ("3-3", "The per-turn orchestration flow."),
    ("3-4", "The router dispatches a turn to one of a registry of peer paths."),
    ("3-5", "The diagnosis evidence milestone as a parallel DAG."),
    ("3-6", "The Concierge consults the CDSS reasoning engine (shared sufficiency)."),
    ("4-1", "Source-code package structure of the system."),
    ("4-2", "The three blackboard tiers and the per-turn ConsultationState bundle."),
    ("4-3", "The lifecycle of one task in the parallel executor."),
    ("4-4", "Sequence of one streamed consultation turn."),
    ("5-1", "Hardware architecture of the robot platform."),
    ("5-2", "The robot consultation workflow."),
    ("5-3", "The complete robot platform: physical components around the software stack."),
    ("5-4", "The assembled robot platform (front view)."),
    ("5-5", "The robot's head, carrying the animated face and the recognition camera."),
    ("5-6", "The servo-driven motion mechanism."),
    ("5-7", "The control electronics: the ESP32 and the PCA9685 servo driver."),
    ("5-8", "The compute tier and its peripherals."),
    ("5-9", "The robot conducting a bilingual consultation with a patient."),
    ("6-1", "Top-k accuracy of the three configurations with qwen3:14b."),
    ("6-2", "Top-k accuracy of the three configurations with gpt-4o-mini."),
    ("6-3", "The full system with retrieval, compared across the two models."),
    ("6-4", "The effect of retrieval at each rank, computed from Tables 6-1 and 6-2."),
    ("7-1", "The robot platform: implemented capabilities and the validation ahead."),
]
TABLES = [
    ("2-1", "Comparison of related studies."),
    ("2-2", "Identified research gaps."),
    ("2-3", "Comparison between existing studies and the proposed system."),
    ("3-1", "The three blackboard tiers, separated by lifetime."),
    ("3-2", "The three transition kinds a path can request."),
    ("3-3", "Nodes of the diagnosis evidence milestone."),
    ("4-1", "Technology stack and its role in the system."),
    ("4-2", "The controlled-vocabulary enumerations shared across the system."),
    ("4-3", "A representative sample of the deterministic laboratory reference ranges."),
    ("4-4", "Offline test coverage by component."),
    ("5-1", "Robot components, the technology used, and the role of each."),
    ("6-1", "Top-k accuracy with qwen3:14b (interview mode)."),
    ("6-2", "Top-k accuracy with gpt-4o-mini (interview mode)."),
]


def setup(doc):
    s = doc.sections[0]
    s.page_height, s.page_width = Cm(29.7), Cm(21.0)
    for m in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
        setattr(s, m, Cm(3.0))
    n = doc.styles["Normal"]
    n.font.name = BODY; n.font.size = Pt(12)
    n.element.rPr.rFonts.set(qn("w:eastAsia"), BODY)
    n.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    n.paragraph_format.space_after = Pt(0)
    for nm, sz, ctr in (("Heading 1", 18, True), ("Heading 2", 14, False),
                        ("Heading 3", 14, False)):
        st = doc.styles[nm]
        st.font.name = HEAD; st.font.size = Pt(sz); st.font.bold = True
        st.font.color.rgb = RGBColor(0, 0, 0)
        st.paragraph_format.alignment = (WD_ALIGN_PARAGRAPH.CENTER if ctr
                                         else WD_ALIGN_PARAGRAPH.LEFT)


def center(doc, text, *, size=12, bold=False, before=0, after=6, font=BODY):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(before); p.paragraph_format.space_after = Pt(after)
    r = p.add_run(text); r.bold = bold; r.font.size = Pt(size); r.font.name = font
    return p


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def section_title(doc, text):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(14)
    r = p.add_run(text); r.bold = True; r.font.size = Pt(16); r.font.name = HEAD
    return p


def toc_field(doc):
    p = doc.add_paragraph()
    r = p.add_run()
    for kind, payload in (("begin", None), ("instr", 'TOC \\o "1-3" \\h \\z \\u'),
                          ("sep", None), ("text", "Right-click here and choose "
                           "“Update Field” to build the table of contents."),
                          ("end", None)):
        if kind == "instr":
            e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = payload
        elif kind == "text":
            e = OxmlElement("w:t"); e.text = payload
        else:
            e = OxmlElement("w:fldChar")
            e.set(qn("w:fldCharType"), {"begin": "begin", "sep": "separate", "end": "end"}[kind])
        r._r.append(e)


def caption_list(doc, items, label):
    for num, cap in items:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.left_indent = Cm(2.2)
        p.paragraph_format.first_line_indent = Cm(-2.2)
        rb = p.add_run(f"{label} {num}\t"); rb.bold = True
        p.add_run(cap)


ABBREVIATIONS = [
    ("AI", "Artificial Intelligence"),
    ("API", "Application Programming Interface"),
    ("CDSS", "Clinical Decision Support System"),
    ("DAG", "Directed Acyclic Graph"),
    ("DDXPlus", "A public benchmark dataset for automatic medical diagnosis"),
    ("ESP32", "A low-cost Wi-Fi / Bluetooth microcontroller (used as the servo controller)"),
    ("I2C", "Inter-Integrated Circuit (a serial bus)"),
    ("LLM", "Large Language Model"),
    ("MAS", "Multi-Agent System"),
    ("NLP", "Natural Language Processing"),
    ("PCA9685", "A 16-channel pulse-width-modulation servo driver"),
    ("PWM", "Pulse-Width Modulation"),
    ("RAG", "Retrieval-Augmented Generation"),
    ("SSE", "Server-Sent Events"),
    ("STT", "Speech-to-Text"),
    ("TTS", "Text-to-Speech"),
]

ABSTRACT_EN = (
    "This thesis presents the design and implementation of a small bilingual (Arabic and English) "
    "intelligent medical-assistant robot, together with a controlled evaluation of its clinical "
    "reasoning. The robot is a complete system: a physical platform that recognises the patient, "
    "converses by voice, and moves as it speaks, driven by a software brain that conducts the "
    "consultation and performs the medical reasoning. The software deliberately separates the "
    "patient-facing conversation from the medical reasoning: a Concierge — a large language-model "
    "agent — owns the bilingual interview and is the only persona the patient sees, while a separate "
    "Clinical Decision Support System (CDSS) reasoning engine performs the differential diagnosis, "
    "recommends tests, retrieves and appraises evidence, and produces a risk-gated working diagnosis "
    "and a clinician report. The architecture is built from scratch on a shared blackboard, a "
    "parallel task-graph executor, a provider-agnostic model gateway, and independent peer paths, so "
    "that new clinical capabilities — treatment guidance, laboratory-result review, and "
    "knowledge-based re-ranking — are added without modifying existing components. Every diagnosis "
    "and prescription is produced immediately but carries no authority until a clinician approves it, "
    "so the conversation never blocks. On top of this software, the robot platform was fully designed "
    "and implemented and integrated: camera-based patient recognition, bilingual speech input and "
    "output, and six-servo motion driven through an ESP32 microcontroller and a PCA9685 driver; the "
    "robot software is designed to execute on a Raspberry Pi 5 and can also run on a development "
    "laptop during implementation. The reasoning engine was evaluated on the public DDXPlus benchmark "
    "in interview mode across two language models; the full system with retrieval-augmented "
    "generation outperformed a raw language-model interview at every rank, retrieval improved the "
    "coverage of the candidate diagnoses, and the capability of the underlying language model was the "
    "decisive factor. The robot platform is delivered as a working, demonstrable system, and its "
    "on-device validation is identified as future work.")

ABSTRACT_AR = (
    "تقدّم هذه الأطروحة تصميم وتنفيذ روبوت طبّي مساعد ذكي صغير ثنائي اللغة (العربية والإنجليزية)، "
    "إلى جانب تقييم محكوم لاستدلاله السريري. الروبوت نظام متكامل: منصّة مادّية تتعرّف على المريض، "
    "وتحاوره صوتياً، وتتحرّك أثناء حديثها، يقودها عقل برمجي يدير الاستشارة ويؤدّي الاستدلال الطبّي. "
    "ويفصل البرنامج عمداً بين المحادثة المواجِهة للمريض والاستدلال الطبّي: فالوسيط — وكيلٌ قائم على "
    "نموذج لغوي كبير — يملك المقابلة ثنائية اللغة وهو الشخصية الوحيدة التي يراها المريض، بينما يؤدّي "
    "محرّك استدلال منفصل (نظام دعم القرار السريري CDSS) التشخيص التفريقي، ويوصي بالفحوص، ويسترجع "
    "الأدلّة ويقيّمها، وينتج تشخيصاً عملياً مُقيَّداً بالمخاطر وتقريراً للطبيب. وقد بُنيت المعمارية من "
    "الصفر على لوحٍ مشترك، ومنفّذِ مخطّط مهامّ متوازٍ، وبوّابة نماذج مستقلّة عن المزوّد، ومسارات نظيرة "
    "مستقلّة، بحيث تُضاف قدرات سريرية جديدة — إرشاد العلاج، ومراجعة نتائج المختبر، وإعادة الترتيب "
    "المعتمدة على المعرفة — دون تعديل المكوّنات القائمة. ويُنتَج كلّ تشخيص ووصفة فوراً لكن دون أيّ "
    "سلطة حتى يوافق عليها طبيب، فلا تتوقّف المحادثة. وفوق هذا البرنامج، صُمِّمت منصّة الروبوت ونُفِّذت "
    "ودُمِجت بالكامل: التعرّف على المريض عبر الكاميرا، وإدخال الكلام وإخراجه بلغتين، وحركة بستّة "
    "محرّكات سيرفو تُقاد عبر متحكّم ESP32 ومشغّل PCA9685؛ وبرمجية الروبوت مُصمَّمة للعمل على "
    "Raspberry Pi 5 ويمكنها أيضاً العمل على حاسوب محمول للتطوير أثناء التنفيذ. وقد قُيِّم محرّك "
    "الاستدلال على معيار DDXPlus العامّ في وضع المقابلة عبر نموذجين لغويين؛ وتفوّق النظام الكامل مع "
    "التوليد المعزَّز بالاسترجاع على مقابلة نموذج لغوي خام في كلّ الرتب، وحسّن الاسترجاع تغطية "
    "التشخيصات المرشّحة، وكانت قدرة النموذج اللغوي الأساس العامل الحاسم. وتُقدَّم منصّة الروبوت نظاماً "
    "عاملاً قابلاً للعرض، ويُحدَّد التحقّق منها على العتاد بوصفه عملاً مستقبلياً.")


def left(doc, text, *, size=12, bold=False, after=4, italic=False):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_after = Pt(after)
    r = p.add_run(text); r.bold = bold; r.italic = italic
    r.font.size = Pt(size); r.font.name = BODY
    return p


def justify(doc, text, *, size=12):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    r = p.add_run(text); r.font.size = Pt(size); r.font.name = BODY
    return p


def abbrev_list(doc, items):
    for abbr, meaning in items:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(3.0); p.paragraph_format.first_line_indent = Cm(-3.0)
        p.paragraph_format.space_after = Pt(3)
        rb = p.add_run(f"{abbr}\t"); rb.bold = True; rb.font.size = Pt(12); rb.font.name = BODY
        rr = p.add_run(meaning); rr.font.size = Pt(12); rr.font.name = BODY


def rtl_justify(doc, text, *, size=12):
    p = doc.add_paragraph(); _rtl_para(p); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    r = p.add_run(text); r.font.size = Pt(size); r.font.name = "Arial"; _rtl_run(r)
    return p


def build_front():
    doc = Document()
    setup(doc)
    # ── title page ──
    for _ in range(2):
        doc.add_paragraph()
    center(doc, "FACULTY OF ENGINEERING – SABRATHA", size=15, bold=True, after=2)
    center(doc, "[Department] Engineering Department", size=13, after=22)
    center(doc, THESIS_TITLE.upper(), size=18, bold=True, font=HEAD, after=18)
    center(doc, "This project is submitted in partial fulfilment of the requirements for the "
           "degree of Bachelor of Science", after=20)
    center(doc, "By", bold=True, after=4)
    center(doc, "Ahmed Mahroug", size=13, after=2)
    center(doc, "[Second student name, if any]", size=13, after=18)
    center(doc, "Supervisor", bold=True, after=4)
    center(doc, "[Supervisor name]", size=13, after=4)
    center(doc, "Co-Supervisor", bold=True, after=4)
    center(doc, "[Co-supervisor name, if any]", size=13, after=20)
    center(doc, "Sabratha", after=2)
    center(doc, "[Academic Year]")

    # ── committee decision ──
    page_break(doc)
    section_title(doc, "COMMITTEE DECISION")
    center(doc, "Sabratha — Faculty of Engineering", after=2)
    center(doc, "[Department] Engineering Department", after=2)
    center(doc, "Decision of the Examination Committee on the B.Sc. Graduation Project", after=14)
    left(doc, "This thesis entitled:", after=2)
    left(doc, THESIS_TITLE, bold=True, after=8)
    left(doc, "By:", after=2)
    left(doc, "1-  Ahmed Mahroug", bold=True, after=2)
    left(doc, "2-  [Second student name, if any]", bold=True, after=8)
    left(doc, "was successfully defended and approved in its final form on:", after=4)
    center(doc, "DD / MM / YYYY", bold=True, after=14)
    left(doc, "Examination Committee", bold=True, after=6)
    left(doc, "[Committee member name],\t\t(Head)\t\t-----------------", after=4)
    left(doc, "[Committee member name],\t\t(Member)\t-----------------", after=4)
    left(doc, "[Supervisor name],\t\t(Supervisor)\t-----------------", after=12)
    left(doc, "The department has approved this decision:", bold=True, after=6)
    left(doc, "Department Head:  Dr. [name]", after=4)
    left(doc, "Signature:  ……………….…..\t\t\tStamp:", after=4)
    left(doc, "Date:  DD / MM / YYYY", bold=True)

    # ── authorization form ──
    page_break(doc)
    section_title(doc, "AUTHORIZATION FORM")
    center(doc, "Faculty of Engineering – Sabratha", after=14)
    justify(doc, "I/We, Ahmed Mahroug [and second student, if any], authorize the Faculty of "
            "Engineering – Sabratha to supply copies of my/our thesis to libraries, "
            "establishments, or individuals upon their request.")
    doc.add_paragraph()
    left(doc, "Signatures:", bold=True, after=8)
    left(doc, "First Student:  Ahmed Mahroug\t\t………………………", after=6)
    left(doc, "Second Student:  [name]\t\t………………………", after=10)
    left(doc, "Date:  DD / MM / YYYY", bold=True)

    # ── dedication ──
    page_break(doc)
    section_title(doc, "DEDICATION")
    left(doc, "[Write your dedication here.]", italic=True)

    # ── acknowledgements ──
    page_break(doc)
    section_title(doc, "ACKNOWLEDGEMENTS")
    justify(doc, "[Write your acknowledgements here — thank your supervisor, your department, "
            "your family, and anyone who supported this work.]")

    # ── table of contents ──
    page_break(doc)
    section_title(doc, "TABLE OF CONTENTS")
    toc_field(doc)

    # ── lists of figures and tables ──
    page_break(doc)
    section_title(doc, "LIST OF FIGURES")
    caption_list(doc, FIGURES, "Figure")
    doc.add_paragraph()
    section_title(doc, "LIST OF TABLES")
    caption_list(doc, TABLES, "Table")

    # ── list of abbreviations ──
    page_break(doc)
    section_title(doc, "LIST OF ABBREVIATIONS")
    abbrev_list(doc, ABBREVIATIONS)

    # ── abstract (English) ──
    page_break(doc)
    section_title(doc, "ABSTRACT")
    justify(doc, ABSTRACT_EN)

    # ── abstract (Arabic, RTL) ──
    page_break(doc)
    section_title(doc, "الملخص")
    rtl_justify(doc, ABSTRACT_AR)

    out = os.path.join(HERE, "_front_matter.docx")
    doc.save(out)
    return out


def build_references_doc(refs):
    """The single consolidated REFERENCES section, rendered once for the end of the thesis
    (mirrors _thesis_style.ChapterDoc.references: Heading-1 + hanging-indent entries, flagged
    ones highlighted)."""
    doc = Document()
    setup(doc)
    doc.add_heading("REFERENCES", level=1)
    for text, flagged in refs:
        p = doc.add_paragraph(style="List Paragraph")
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Cm(1.0)
        p.paragraph_format.first_line_indent = Cm(-1.0)
        p.paragraph_format.space_after = Pt(6)
        r = p.add_run(text); r.font.size = Pt(12); r.font.name = BODY
        if flagged:
            r.font.highlight_color = 7        # yellow: source not yet in papers/ — verify
    out = os.path.join(HERE, "_references.docx")
    doc.save(out)
    return out


def main():
    front = build_front()
    master = Document(front)
    composer = Composer(master)
    for ch in CHAPTERS:
        path = os.path.join(HERE, ch)
        # start each chapter on a new page
        master.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        composer.append(Document(path))
    # one consolidated reference list after Chapter 7
    refs = build_references_doc(ALL_REFERENCES)
    master.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    composer.append(Document(refs))
    out = os.path.join(HERE, os.environ.get("THESIS_OUT", "Thesis_Full.docx"))
    composer.save(out)
    for tmp in (front, refs):                 # clean up the temp parts
        try:
            os.remove(tmp)
        except OSError:
            pass
    print("wrote", out)


if __name__ == "__main__":
    main()
