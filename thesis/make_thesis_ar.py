# -*- coding: utf-8 -*-
"""
thesis/make_thesis_ar.py
------------------------
Assemble the Arabic (RTL) translated thesis into one file, mirroring the English edition:
Arabic front matter (title page, committee decision, authorization, dedication, acknowledgements,
auto Table of Contents, Lists of Figures/Tables/Abbreviations, Arabic abstract) + the seven
Chapter_N_AR.docx files + one consolidated REFERENCES list. Output: thesis/Thesis_Full_AR.docx

This is the user's verification copy; the authoritative reference remains the English thesis.
References stay in Latin (English author-year), rendered left-to-right inside the RTL document.
"""
from __future__ import annotations
import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_BREAK
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docxcompose.composer import Composer
from _thesis_ar import _rtl_para, _rtl_run, _el
from _references import ALL_REFERENCES

HERE = os.path.dirname(os.path.abspath(__file__))
AR = "Arial"
CHAPTERS = [f"Chapter_{i}_AR.docx" for i in range(1, 8)]

THESIS_TITLE_AR = "تصميم وتنفيذ روبوت طبّي ذكي بنظام دعم قرار سريري معزَّز بالاسترجاع"

# Lists of figures/tables in reading order, with their Arabic captions (numbers match the chapters).
FIGURES = [
    ("1-1", "نظرة عامة عالية المستوى على الروبوت الطبّي الذكي."),
    ("2-1", "تطوّر تقنيات تخصيص نماذج اللغة الكبيرة."),
    ("2-2", "المعمارية العامّة للتوليد المعزَّز بالاسترجاع."),
    ("2-3", "تطوّر أنظمة RAG الطبّية."),
    ("2-4", "عملية التشخيص المحادثي (حلقة تكرارية)."),
    ("2-5", "المعماريات أحادية الوكيل مقابل متعدّدة الوكلاء."),
    ("3-1", "المعمارية الطبقية للنظام المقترَح."),
    ("3-2", "طبقات اللوح الثلاث، مُجمَّعةً لكلّ دور في ConsultationState."),
    ("3-3", "تدفّق التنسيق لكلّ دور."),
    ("3-4", "يوزّع الموجّه الدور إلى أحد سجلّ من المسارات النظيرة."),
    ("3-5", "معلَم أدلّة التشخيص كمخطّط متوازٍ موجَّه لا دوري."),
    ("3-6", "يملك الوسيط المحادثة ويستشير محرّك CDSS عبر ReasoningFacade."),
    ("4-1", "بنية حزم الشيفرة المصدرية للنظام."),
    ("4-2", "طبقات اللوح الثلاث وحزمة ConsultationState لكلّ دور."),
    ("4-3", "دورة حياة المهمّة الواحدة في المنفّذ المتوازي."),
    ("4-4", "تسلسل دور استشارة مُبَثّ واحد."),
    ("5-1", "معمارية عتاد منصّة الروبوت."),
    ("5-2", "سير عمل استشارة الروبوت."),
    ("5-3", "منصّة الروبوت الكاملة: المكوّنات المادّية حول الحزمة البرمجية."),
    ("5-4", "منصّة الروبوت المُجمَّعة (منظر أمامي)."),
    ("5-5", "رأس الروبوت، حاملاً الوجه المتحرّك وكاميرا التعرّف."),
    ("5-6", "آلية الحركة المُدارة بالسيرفو."),
    ("5-7", "الإلكترونيات المتحكِّمة: متحكّم ESP32 ومشغّل PCA9685."),
    ("5-8", "طبقة الحوسبة وملحقاتها."),
    ("5-9", "الروبوت يُجري استشارة ثنائية اللغة مع مريض."),
    ("6-1", "دقّة top-k للتهيئات الثلاث مع qwen3:14b."),
    ("6-2", "دقّة top-k للتهيئات الثلاث مع gpt-4o-mini."),
    ("6-3", "النظام الكامل مع الاسترجاع، مقارَناً عبر النموذجين."),
    ("6-4", "أثر الاسترجاع في كلّ رتبة، محسوباً من الجدولين 6-1 و6-2."),
    ("7-1", "منصّة الروبوت: القدرات المُنفَّذة والتحقّق الذي يبقى عملاً مستقبلياً."),
]
TABLES = [
    ("2-1", "مقارنة الدراسات ذات الصلة."),
    ("2-2", "فجوات البحث المحدَّدة."),
    ("2-3", "مقارنة بين الدراسات القائمة والنظام المقترَح."),
    ("3-1", "طبقات اللوح الثلاث، مفصولةً بحسب العمر."),
    ("3-2", "أنواع الانتقال الثلاثة التي يطلبها المسار."),
    ("3-3", "عقد معلَم أدلّة التشخيص."),
    ("4-1", "حزمة التقنيات ودورها في النظام."),
    ("4-2", "التعدادات المفرداتية المضبوطة المشتركة عبر النظام."),
    ("4-3", "عيّنة تمثيلية من المديات المرجعية المختبرية الحتمية."),
    ("4-4", "تغطية الاختبار دون اتصال حسب المكوّن."),
    ("5-1", "مكوّنات الروبوت، والتقنية المستخدمة، ودور كلّ منها."),
    ("6-1", "دقّة top-k مع qwen3:14b (وضع المقابلة)."),
    ("6-2", "دقّة top-k مع gpt-4o-mini (وضع المقابلة)."),
]
ABBREVIATIONS = [
    ("AI", "الذكاء الاصطناعي"),
    ("API", "واجهة برمجة التطبيقات"),
    ("CDSS", "نظام دعم القرار السريري"),
    ("DAG", "مخطّط موجَّه لا دوري"),
    ("DDXPlus", "مجموعة بيانات معيارية عامّة للتشخيص الطبّي الآلي"),
    ("ESP32", "متحكّم دقيق منخفض الكلفة (يُستخدَم متحكّماً للسيرفو)"),
    ("I2C", "ناقل تسلسلي بين الدوائر المتكاملة"),
    ("LLM", "نموذج لغوي كبير"),
    ("MAS", "نظام متعدّد الوكلاء"),
    ("NLP", "معالجة اللغة الطبيعية"),
    ("PCA9685", "مشغّل سيرفو بستّ عشرة قناة لتعديل عرض النبضة"),
    ("PWM", "تعديل عرض النبضة"),
    ("RAG", "التوليد المعزَّز بالاسترجاع"),
    ("SSE", "أحداث يرسلها الخادم"),
    ("STT", "تحويل الكلام إلى نصّ"),
    ("TTS", "تحويل النصّ إلى كلام"),
]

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


def setup(doc):
    s = doc.sections[0]
    s.page_height, s.page_width = Cm(29.7), Cm(21.0)
    for m in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
        setattr(s, m, Cm(3.0))
    s._sectPr.append(_el("bidi"))
    n = doc.styles["Normal"]
    n.font.name = AR; n.font.size = Pt(13)
    n.element.rPr.rFonts.set(qn("w:cs"), AR)
    n.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    n.paragraph_format.space_after = Pt(0)


def center(doc, text, *, size=13, bold=False, before=0, after=8):
    p = doc.add_paragraph(); _rtl_para(p); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(before); p.paragraph_format.space_after = Pt(after)
    r = p.add_run(text); r.bold = bold; r.font.size = Pt(size); r.font.name = AR; _rtl_run(r)


def right(doc, text, *, size=13, bold=False, after=4, italic=False):
    p = doc.add_paragraph(); _rtl_para(p); p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.space_after = Pt(after)
    r = p.add_run(text); r.bold = bold; r.italic = italic; r.font.size = Pt(size); r.font.name = AR
    _rtl_run(r)


def justify(doc, text, *, size=13):
    p = doc.add_paragraph(); _rtl_para(p); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    r = p.add_run(text); r.font.size = Pt(size); r.font.name = AR; _rtl_run(r)


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def section_title(doc, text):
    p = doc.add_paragraph(); _rtl_para(p); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(14)
    r = p.add_run(text); r.bold = True; r.font.size = Pt(16); r.font.name = AR; _rtl_run(r)


def toc_field(doc):
    p = doc.add_paragraph(); _rtl_para(p)
    r = p.add_run()
    for kind, payload in (("begin", None), ("instr", 'TOC \\o "1-3" \\h \\z \\u'),
                          ("sep", None),
                          ("text", "انقر بزرّ الفأرة الأيمن هنا واختر «تحديث الحقل» لبناء الفهرس."),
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
        p = doc.add_paragraph(); _rtl_para(p); p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.right_indent = Cm(2.2); p.paragraph_format.first_line_indent = Cm(-2.2)
        rb = p.add_run(f"{label} {num}\t"); rb.bold = True; rb.font.name = AR; _rtl_run(rb)
        rt = p.add_run(cap); rt.font.name = AR; _rtl_run(rt)


def abbrev_list(doc, items):
    for abbr, meaning in items:
        p = doc.add_paragraph(); _rtl_para(p); p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.right_indent = Cm(3.0); p.paragraph_format.first_line_indent = Cm(-3.0)
        p.paragraph_format.space_after = Pt(3)
        rb = p.add_run(f"{abbr}\t"); rb.bold = True; rb.font.size = Pt(13); rb.font.name = AR
        _rtl_run(rb)
        rr = p.add_run(meaning); rr.font.size = Pt(13); rr.font.name = AR; _rtl_run(rr)


def build_front():
    doc = Document(); setup(doc)
    # ── title page ──
    for _ in range(2):
        doc.add_paragraph()
    center(doc, "كلية الهندسة – صبراتة", size=16, bold=True, after=2)
    center(doc, "قسم الهندسة [القسم]", size=13, after=24)
    center(doc, THESIS_TITLE_AR, size=19, bold=True, after=8)
    center(doc, "(نسخة عربية مترجمة للمراجعة والتحقّق — المرجع الرسمي هو النسخة الإنجليزية)",
           size=11, after=20)
    center(doc, "مشروع مُقدَّم استكمالاً لمتطلّبات درجة البكالوريوس في العلوم", size=12, after=18)
    center(doc, "إعداد", size=12, bold=True, after=4)
    center(doc, "أحمد محروق", size=14, after=2)
    center(doc, "[اسم الطالب الثاني إن وُجد]", size=13, after=16)
    center(doc, "إشراف", size=12, bold=True, after=4)
    center(doc, "[اسم المشرف]", size=13, after=4)
    center(doc, "[اسم المشرف المساعد إن وُجد]", size=13, after=18)
    center(doc, "صبراتة", size=12, after=2)
    center(doc, "[العام الدراسي]", size=12)

    # ── committee decision ──
    page_break(doc)
    section_title(doc, "قرار لجنة المناقشة")
    center(doc, "صبراتة — كلية الهندسة", after=2)
    center(doc, "قسم الهندسة [القسم]", after=2)
    center(doc, "قرار لجنة المناقشة في مشروع تخرّج البكالوريوس", after=14)
    right(doc, "هذه الأطروحة المعنونة بـ:", after=2)
    right(doc, THESIS_TITLE_AR, bold=True, after=8)
    right(doc, "إعداد:", after=2)
    right(doc, "1-  أحمد محروق", bold=True, after=2)
    right(doc, "2-  [اسم الطالب الثاني إن وُجد]", bold=True, after=8)
    right(doc, "نوقشت وأُجيزت في صورتها النهائية بتاريخ:", after=4)
    center(doc, "يوم / شهر / سنة", bold=True, after=14)
    right(doc, "لجنة المناقشة", bold=True, after=6)
    right(doc, "[اسم العضو]،\t\t(رئيساً)\t\t-----------------", after=4)
    right(doc, "[اسم العضو]،\t\t(عضواً)\t\t-----------------", after=4)
    right(doc, "[اسم المشرف]،\t\t(مشرفاً)\t\t-----------------", after=12)
    right(doc, "اعتمد القسم هذا القرار:", bold=True, after=6)
    right(doc, "رئيس القسم:  د. [الاسم]", after=4)
    right(doc, "التوقيع:  ……………….…..\t\t\tالختم:", after=4)
    right(doc, "التاريخ:  يوم / شهر / سنة", bold=True)

    # ── authorization ──
    page_break(doc)
    section_title(doc, "نموذج التفويض")
    center(doc, "كلية الهندسة – صبراتة", after=14)
    justify(doc, "أفوّض/نفوّض أنا أحمد محروق [والطالب الثاني إن وُجد] كلية الهندسة – صبراتة في تزويد "
            "المكتبات والمؤسّسات والأفراد بنسخ من أطروحتي/أطروحتنا عند طلبهم.")
    doc.add_paragraph()
    right(doc, "التواقيع:", bold=True, after=8)
    right(doc, "الطالب الأوّل:  أحمد محروق\t\t………………………", after=6)
    right(doc, "الطالب الثاني:  [الاسم]\t\t………………………", after=10)
    right(doc, "التاريخ:  يوم / شهر / سنة", bold=True)

    # ── dedication ──
    page_break(doc)
    section_title(doc, "الإهداء")
    right(doc, "[اكتب الإهداء هنا.]", italic=True)

    # ── acknowledgements ──
    page_break(doc)
    section_title(doc, "شكر وتقدير")
    justify(doc, "[اكتب الشكر والتقدير هنا — اشكر مشرفك، وقسمك، وعائلتك، وكلّ من دعم هذا العمل.]")

    # ── table of contents ──
    page_break(doc)
    section_title(doc, "فهرس المحتويات")
    toc_field(doc)

    # ── lists of figures and tables ──
    page_break(doc)
    section_title(doc, "قائمة الأشكال")
    caption_list(doc, FIGURES, "الشكل")
    doc.add_paragraph()
    section_title(doc, "قائمة الجداول")
    caption_list(doc, TABLES, "الجدول")

    # ── list of abbreviations ──
    page_break(doc)
    section_title(doc, "قائمة المختصرات")
    abbrev_list(doc, ABBREVIATIONS)

    # ── abstract (Arabic) ──
    page_break(doc)
    section_title(doc, "الملخص")
    justify(doc, ABSTRACT_AR)

    out = os.path.join(HERE, "_front_ar.docx"); doc.save(out); return out


def build_references(refs):
    """One consolidated REFERENCES list (Arabic heading; entries stay in Latin, rendered LTR)."""
    doc = Document(); setup(doc)
    section_title(doc, "المراجع")
    for text, flagged in refs:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.left_indent = Cm(1.0); p.paragraph_format.first_line_indent = Cm(-1.0)
        p.paragraph_format.space_after = Pt(6)
        r = p.add_run(text); r.font.size = Pt(12); r.font.name = AR
        if flagged:
            r.font.highlight_color = 7        # yellow: source not yet in papers/ — verify
    out = os.path.join(HERE, "_refs_ar.docx"); doc.save(out); return out


def main():
    present = [c for c in CHAPTERS if os.path.exists(os.path.join(HERE, c))]
    front = build_front()
    master = Document(front)
    composer = Composer(master)
    for ch in present:
        master.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        composer.append(Document(os.path.join(HERE, ch)))
    refs = build_references(ALL_REFERENCES)
    master.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    composer.append(Document(refs))
    out = os.path.join(HERE, os.environ.get("THESIS_AR_OUT", "Thesis_Full_AR.docx"))
    composer.save(out)
    for tmp in (front, refs):
        try:
            os.remove(tmp)
        except OSError:
            pass
    print("merged:", present)
    print("wrote", out)


if __name__ == "__main__":
    main()
