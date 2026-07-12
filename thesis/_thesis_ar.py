# -*- coding: utf-8 -*-
"""
thesis/_thesis_ar.py
--------------------
Right-to-left Arabic builder for the translated thesis (for the user to verify the wording).
Mirrors the English ChapterDoc but: RTL section + paragraphs, Arabic font, manual section numbers
(no auto-numbering), RTL tables. Figures stay as the English PNGs with an Arabic caption.
"""
from __future__ import annotations
import os
import re
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "figures")
PHOTOS = os.path.join(HERE, "photos")
AR = "Arial"          # renders Arabic + Latin well
MATH = "Cambria Math"
HDR_FILL = "D6E4F0"; ALT_FILL = "F2F7FB"
CONTENT_CM = 21.0 - 6.0   # 15.0, mirrors the English builder
# Equations and pseudocode stay LTR/Latin even inside the RTL document, matching the
# thesis convention that code listings are kept in English.
ALGO_KEYWORDS = {
    "for", "while", "if", "else", "then", "do", "end", "repeat", "until", "return",
    "and", "or", "not", "in", "each", "foreach", "to", "break", "continue",
}


def _el(tag, **a):
    e = OxmlElement(tag if ":" in tag else f"w:{tag}")
    for k, v in a.items():
        e.set(qn(f"w:{k}"), str(v))
    return e


def _rtl_para(p):
    pPr = p._p.get_or_add_pPr()
    if pPr.find(qn("w:bidi")) is None:
        bidi = _el("bidi")
        pStyle = pPr.find(qn("w:pStyle"))
        (pStyle.addnext(bidi) if pStyle is not None else pPr.insert(0, bidi))


def _rtl_run(r):
    r._r.get_or_add_rPr().append(_el("rtl", val=1))


class ArDoc:
    def __init__(self):
        self.doc = Document()
        self._page(); self._styles()
        # whole section is right-to-left
        self.doc.sections[0]._sectPr.append(_el("bidi"))

    def _page(self):
        s = self.doc.sections[0]
        s.page_height, s.page_width = Cm(29.7), Cm(21.0)
        for m in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
            setattr(s, m, Cm(3.0))

    def _styles(self):
        n = self.doc.styles["Normal"]
        n.font.name = AR; n.font.size = Pt(13)
        rf = n.element.rPr.rFonts
        rf.set(qn("w:cs"), AR); rf.set(qn("w:eastAsia"), AR)
        n.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        n.paragraph_format.space_after = Pt(6)
        for nm, sz, ctr in (("Heading 1", 18, True), ("Heading 2", 15, False),
                            ("Heading 3", 14, False), ("Heading 4", 13, False)):
            st = self.doc.styles[nm]
            st.font.name = AR; st.font.size = Pt(sz); st.font.bold = True
            st.font.color.rgb = RGBColor(0, 0, 0)
            st.element.rPr.rFonts.set(qn("w:cs"), AR)
            st.paragraph_format.alignment = (WD_ALIGN_PARAGRAPH.CENTER if ctr
                                             else WD_ALIGN_PARAGRAPH.RIGHT)
            st.paragraph_format.space_before = Pt(10); st.paragraph_format.space_after = Pt(6)
        try:
            cap = self.doc.styles["Caption"]
        except KeyError:
            cap = self.doc.styles.add_style("Caption", WD_STYLE_TYPE.PARAGRAPH)
        cap.font.name = AR; cap.font.size = Pt(11); cap.font.italic = True
        cap.font.color.rgb = RGBColor(0x33, 0x33, 0x33)

    # ── content ──
    def chapter_title(self, text):
        p = self.doc.add_heading(text, level=1)
        _rtl_para(p)
        for r in p.runs:
            _rtl_run(r)
        return p

    def h(self, level, text):
        p = self.doc.add_heading(text, level=level)
        _rtl_para(p)
        for r in p.runs:
            _rtl_run(r)
        return p

    def body(self, text):
        p = self.doc.add_paragraph()
        _rtl_para(p); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r = p.add_run(text); _rtl_run(r)
        return p

    def lead(self, label, text):
        p = self.doc.add_paragraph()
        _rtl_para(p); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        rb = p.add_run(label.rstrip() + "  "); rb.bold = True; _rtl_run(rb)
        rt = p.add_run(text); _rtl_run(rt)
        return p

    def bullets(self, items):
        for it in items:
            p = self.doc.add_paragraph()
            _rtl_para(p); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.right_indent = Cm(0.8)
            if isinstance(it, tuple):
                rb = p.add_run("•  " + it[0].rstrip() + "  "); rb.bold = True; _rtl_run(rb)
                rt = p.add_run(it[1]); _rtl_run(rt)
            else:
                r = p.add_run("•  " + it); _rtl_run(r)

    def numbered(self, items):
        for i, it in enumerate(items, 1):
            p = self.doc.add_paragraph()
            _rtl_para(p); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.right_indent = Cm(0.8)
            if isinstance(it, tuple):
                rb = p.add_run(f"{i}.  " + it[0].rstrip() + "  "); rb.bold = True; _rtl_run(rb)
                rt = p.add_run(it[1]); _rtl_run(rt)
            else:
                r = p.add_run(f"{i}.  " + it); _rtl_run(r)

    def quote(self, text):
        p = self.doc.add_paragraph()
        _rtl_para(p); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.right_indent = Cm(0.8); p.paragraph_format.left_indent = Cm(0.8)
        r = p.add_run(text); r.italic = True; _rtl_run(r)

    def figure(self, png, caption, width_cm=12.0):
        p = self.doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(os.path.join(FIG, png), width=Cm(width_cm))
        c = self.doc.add_paragraph(style="Caption"); _rtl_para(c)
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = c.add_run(caption); _rtl_run(r)

    def photo(self, png, caption, width_cm=11.0):
        """A photographic figure loaded from thesis/photos/, Arabic caption."""
        p = self.doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(os.path.join(PHOTOS, png), width=Cm(width_cm))
        c = self.doc.add_paragraph(style="Caption"); _rtl_para(c)
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = c.add_run(caption); _rtl_run(r)

    def equation(self, parts, number, *, note=None):
        """A numbered display equation. `parts` is a string or a list of (text, italic)
        segments (same data as the English edition — the maths is universal). The equation
        is centred LTR in Cambria Math with a manual number '(number)' at the left margin;
        `note` is an Arabic RTL 'where ...' line below."""
        p = self.doc.add_paragraph()
        pf = p.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT   # maths stays LTR
        pf.space_before = Pt(8); pf.space_after = Pt(4)
        pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
        pf.tab_stops.add_tab_stop(Cm(CONTENT_CM / 2), WD_TAB_ALIGNMENT.CENTER)
        pf.tab_stops.add_tab_stop(Cm(CONTENT_CM), WD_TAB_ALIGNMENT.RIGHT)
        p.add_run("\t")
        if isinstance(parts, str):
            parts = [(parts, False)]
        for txt, italic in parts:
            r = p.add_run(txt); r.font.name = MATH; r.font.size = Pt(12); r.font.italic = italic
            rpr = r._element.get_or_add_rPr()
            rf = rpr.find(qn("w:rFonts"))
            if rf is None:
                rf = OxmlElement("w:rFonts"); rpr.insert(0, rf)
            rf.set(qn("w:cs"), MATH)
        rn = p.add_run(f"\t({number})"); rn.font.name = AR; rn.font.size = Pt(12)
        if note:
            q = self.doc.add_paragraph(); _rtl_para(q); q.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            q.paragraph_format.right_indent = Cm(0.8)
            q.paragraph_format.space_before = Pt(0); q.paragraph_format.space_after = Pt(6)
            rq = q.add_run(note); rq.font.size = Pt(11); _rtl_run(rq)
        return p

    def algorithm(self, caption, lines, *, keywords=None):
        """A numbered pseudocode block with an Arabic RTL caption; the pseudocode itself
        stays English/LTR (line-numbered, control-flow keywords bold), matching the
        convention that code listings are kept in English."""
        kw = keywords or ALGO_KEYWORDS
        c = self.doc.add_paragraph(style="Caption"); _rtl_para(c)
        c.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        _rtl_run(c.add_run(caption))
        p = self.doc.add_paragraph()
        pPr = p._p.get_or_add_pPr()
        pbdr = OxmlElement("w:pBdr")
        for edge in ("top", "left", "bottom", "right"):
            pbdr.append(_el(edge, val="single", sz="4", space="6", color="C8C8C8"))
        pPr.append(pbdr); pPr.append(_el("shd", val="clear", color="auto", fill="FBF8F1"))
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT   # pseudocode stays LTR
        width = len(str(len(lines)))
        for i, ln in enumerate(lines):
            stripped = ln.lstrip(" ")
            indent = len(ln) - len(stripped)
            rn = p.add_run(str(i + 1).rjust(width, " ") + "  ")
            rn.font.name = "Consolas"; rn.font.size = Pt(8)
            rn.font.color.rgb = RGBColor(0x99, 0x99, 0x99)
            if indent:
                ri = p.add_run(" " * indent); ri.font.name = AR; ri.font.size = Pt(10.5)
            for tok in re.split(r"(\s+)", stripped):
                if not tok:
                    continue
                r = p.add_run(tok); r.font.name = AR; r.font.size = Pt(10.5)
                if tok.strip().rstrip(":").lower() in kw:
                    r.bold = True
            if i < len(lines) - 1:
                p.add_run().add_break()
        return p

    def code(self, caption, lines):
        c = self.doc.add_paragraph(style="Caption"); _rtl_para(c)
        c.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        _rtl_run(c.add_run(caption))
        p = self.doc.add_paragraph()
        pPr = p._p.get_or_add_pPr()
        pbdr = OxmlElement("w:pBdr")
        for edge in ("top", "left", "bottom", "right"):
            pbdr.append(_el(edge, val="single", sz="4", space="6", color="C8C8C8"))
        pPr.append(pbdr); pPr.append(_el("shd", val="clear", color="auto", fill="F5F5F5"))
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT  # code stays LTR
        for i, ln in enumerate(lines):
            r = p.add_run(ln if ln else " "); r.font.name = "Consolas"; r.font.size = Pt(9)
            if i < len(lines) - 1:
                r.add_break()

    def table(self, caption, headers, rows, widths_cm, *, body_size=10, hdr_size=10,
              center_from=1):
        c = self.doc.add_paragraph(style="Caption"); _rtl_para(c)
        c.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        _rtl_run(c.add_run(caption))
        t = self.doc.add_table(rows=1, cols=len(headers))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER; t.autofit = False
        tblPr = t._tbl.tblPr
        tblPr.append(_el("tblLayout", type="fixed"))
        tblPr.append(_el("bidiVisual"))   # mirror columns right-to-left
        b = OxmlElement("w:tblBorders")
        for e in ("top", "left", "bottom", "right", "insideH", "insideV"):
            b.append(_el(e, val="single", sz="4", space="0", color="9DB7CE"))
        tblPr.append(b)
        self._row(t.rows[0].cells, headers, hdr_size, True, HDR_FILL, center_from)
        for ri, row in enumerate(rows):
            cells = t.add_row().cells
            self._row(cells, row, body_size, False, ALT_FILL if ri % 2 else None, center_from)
        for i, w in enumerate(widths_cm):
            for r in t.rows:
                r.cells[i].width = Cm(w)
        self.doc.add_paragraph()

    def _row(self, cells, vals, size, bold, fill, center_from):
        for i, v in enumerate(vals):
            cell = cells[i]; cell.text = ""
            p = cell.paragraphs[0]; _rtl_para(p)
            p.alignment = (WD_ALIGN_PARAGRAPH.RIGHT if i < center_from
                           else WD_ALIGN_PARAGRAPH.CENTER)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            r = p.add_run(str(v)); r.bold = bold or (i == 0 and center_from > 0)
            r.font.size = Pt(size); r.font.name = AR; _rtl_run(r)
            tcPr = cell._tc.get_or_add_tcPr()
            if fill:
                tcPr.append(_el("shd", val="clear", color="auto", fill=fill))
            for tag, val in (("top", "40"), ("bottom", "40"), ("left", "70"), ("right", "70")):
                m = OxmlElement("w:tcMar"); m.append(_el(tag, w=val, type="dxa")); tcPr.append(m)

    def save(self, path):
        self.doc.save(path); return path
