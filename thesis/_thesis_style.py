# -*- coding: utf-8 -*-
"""
thesis/_thesis_style.py
-----------------------
Shared builder that produces thesis chapters as .docx matching the Sabratha Faculty of
Engineering standard (A4, 3 cm margins; body Calibri 12 / 1.5 / justified; headings Cambria;
Caption Calibri 11 italic). Headings are AUTO-NUMBERED via a real multilevel numbering bound
per chapter ("2.1", "2.1.1", "2.1.1.1"). Captions are "Figure C-n" / "Table C-n". Citations are
author-year; references use the template's Author (Year) format.

Used by make_ch1_docx.py and make_ch2_docx.py.
"""
from __future__ import annotations
import os
import re
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "figures")
PHOTOS = os.path.join(HERE, "photos")

BODY = "Calibri"
HEAD = "Cambria"
MATH = "Cambria Math"
HDR_FILL = "D6E4F0"
ALT_FILL = "F2F7FB"
WORD = {1: "ONE", 2: "TWO", 3: "THREE", 4: "FOUR", 5: "FIVE", 6: "SIX", 7: "SEVEN"}
CHK, NO, PART = "✓", "✗", "Partial"
# Control-flow words highlighted (bold) inside an algorithm block so pseudocode reads
# as pseudocode rather than as one of the Python code listings.
ALGO_KEYWORDS = {
    "for", "while", "if", "else", "then", "do", "end", "repeat", "until", "return",
    "and", "or", "not", "in", "each", "foreach", "to", "break", "continue",
}


def _el(tag, **attrs):
    e = OxmlElement(tag if ":" in tag else f"w:{tag}")
    for k, v in attrs.items():
        e.set(qn(f"w:{k}"), str(v))
    return e


class ChapterDoc:
    def __init__(self, chapter_num: int, chapter_title: str):
        self.n = chapter_num
        self.doc = Document()
        self._setup_page()
        self._setup_styles()
        self.num_id = self._add_heading_numbering(str(chapter_num))
        self._list_ids: dict[str, int] = {}
        # chapter title (H1, unnumbered, centered)
        self.doc.add_heading(f"CHAPTER {WORD[chapter_num]}: {chapter_title}", level=1)

    # ── setup ────────────────────────────────────────────────────────────────
    def _setup_page(self):
        s = self.doc.sections[0]
        s.page_height = Cm(29.7); s.page_width = Cm(21.0)
        for m in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
            setattr(s, m, Cm(3.0))
        self.content_cm = 21.0 - 6.0  # 15.0

    def _setup_styles(self):
        d = self.doc
        normal = d.styles["Normal"]
        normal.font.name = BODY; normal.font.size = Pt(12)
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), BODY)
        nf = normal.paragraph_format
        nf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        nf.space_before = Pt(9); nf.space_after = Pt(0)
        nf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

        def hd(name, size, *, italic=False, center=False, before=0, after=0):
            st = d.styles[name]
            st.font.name = HEAD; st.font.size = Pt(size)
            st.font.bold = True; st.font.italic = italic
            st.font.color.rgb = RGBColor(0, 0, 0)
            st.element.rPr.rFonts.set(qn("w:eastAsia"), HEAD)
            pf = st.paragraph_format
            pf.line_spacing = 1.15
            pf.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
            pf.space_before = Pt(before); pf.space_after = Pt(after)
            pf.keep_with_next = True

        hd("Heading 1", 18, center=True, before=0, after=12)
        hd("Heading 2", 14, before=12, after=0)
        hd("Heading 3", 14, italic=True, before=12, after=0)
        hd("Heading 4", 12, before=8, after=0)

        try:
            cap = d.styles["Caption"]
        except KeyError:
            cap = d.styles.add_style("Caption", WD_STYLE_TYPE.PARAGRAPH)
        cap.font.name = BODY; cap.font.size = Pt(11); cap.font.italic = True
        cap.font.color.rgb = RGBColor(0x33, 0x33, 0x33)
        cap.paragraph_format.line_spacing = 1.15
        cap.paragraph_format.space_after = Pt(6)

    # ── numbering (multilevel, bound per chapter) ────────────────────────────
    def _numbering_el(self):
        return self.doc.part.numbering_part.element

    def _next_ids(self):
        numbering = self._numbering_el()
        abs_ids = [int(a.get(qn("w:abstractNumId")))
                   for a in numbering.findall(qn("w:abstractNum"))]
        num_ids = [int(n.get(qn("w:numId"))) for n in numbering.findall(qn("w:num"))]
        return (max(abs_ids) + 1 if abs_ids else 100,
                max(num_ids) + 1 if num_ids else 100)

    def _append_abstract_and_num(self, abstract):
        numbering = self._numbering_el()
        first_num = numbering.find(qn("w:num"))
        if first_num is not None:
            first_num.addprevious(abstract)
        else:
            numbering.append(abstract)
        abs_id = int(abstract.get(qn("w:abstractNumId")))
        _, num_id = self._next_ids()
        num = _el("num", numId=num_id)
        num.append(_el("abstractNumId", val=abs_id))
        numbering.append(num)
        return num_id

    def _add_heading_numbering(self, chapter: str) -> int:
        abs_id, _ = self._next_ids()
        abstract = _el("abstractNum", abstractNumId=abs_id)
        abstract.append(_el("multiLevelType", val="multilevel"))
        for ilvl in range(4):
            counters = ".".join(f"%{i + 1}" for i in range(ilvl + 1))
            lvl = _el("lvl", ilvl=ilvl)
            lvl.append(_el("start", val=1))
            lvl.append(_el("numFmt", val="decimal"))
            lvl.append(_el("suff", val="space"))
            lvl.append(_el("lvlText", val=f"{chapter}.{counters}"))
            lvl.append(_el("lvlJc", val="left"))
            ppr = OxmlElement("w:pPr")
            ppr.append(_el("ind", left=0, firstLine=0))
            lvl.append(ppr)
            abstract.append(lvl)
        return self._append_abstract_and_num(abstract)

    def _simple_list(self, key: str, fmt: str, lvl_text: str) -> int:
        if key in self._list_ids:
            return self._list_ids[key]
        abs_id, _ = self._next_ids()
        abstract = _el("abstractNum", abstractNumId=abs_id)
        abstract.append(_el("multiLevelType", val="singleLevel"))
        lvl = _el("lvl", ilvl=0)
        lvl.append(_el("start", val=1))
        lvl.append(_el("numFmt", val=fmt))
        lvl.append(_el("lvlText", val=lvl_text))
        lvl.append(_el("lvlJc", val="left"))
        ppr = OxmlElement("w:pPr")
        ppr.append(_el("ind", left=714, hanging=357))
        lvl.append(ppr)
        if fmt == "bullet":
            rpr = OxmlElement("w:rPr")
            rpr.append(_el("rFonts", ascii="Symbol", hAnsi="Symbol", hint="default"))
            lvl.append(rpr)
        abstract.append(lvl)
        nid = self._append_abstract_and_num(abstract)
        self._list_ids[key] = nid
        return nid

    @staticmethod
    def _apply_numpr(paragraph, num_id, ilvl):
        pPr = paragraph._p.get_or_add_pPr()
        numPr = pPr.get_or_add_numPr()
        numPr.get_or_add_ilvl().val = ilvl
        numPr.get_or_add_numId().val = num_id

    # ── content helpers ──────────────────────────────────────────────────────
    def h(self, level, text):
        """level 2/3/4 -> auto-numbered (2.1, 2.1.1, 2.1.1.1)."""
        p = self.doc.add_heading(text, level=level)
        self._apply_numpr(p, self.num_id, level - 2)
        return p

    def body(self, text):
        return self.doc.add_paragraph(text)

    def lead(self, label, text):
        """Bold lead-in followed by body text in one justified paragraph."""
        p = self.doc.add_paragraph()
        r = p.add_run(label.rstrip() + "  "); r.bold = True
        p.add_run(text)
        return p

    def numbered(self, items, key="num"):
        nid = self._simple_list(key, "decimal", "%1.")
        for it in items:
            p = self.doc.add_paragraph(style="List Paragraph")
            self._apply_numpr(p, nid, 0)
            if isinstance(it, tuple):
                r = p.add_run(it[0].rstrip() + "  "); r.bold = True
                p.add_run(it[1])
            else:
                p.add_run(it)

    def bullets(self, items, key="bul"):
        nid = self._simple_list(key, "bullet", "")
        for it in items:
            p = self.doc.add_paragraph(style="List Paragraph")
            self._apply_numpr(p, nid, 0)
            if isinstance(it, tuple):
                r = p.add_run(it[0].rstrip() + "  "); r.bold = True
                p.add_run(it[1])
            else:
                p.add_run(it)

    def quote(self, text):
        p = self.doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.8)
        p.paragraph_format.right_indent = Cm(0.8)
        r = p.add_run(text); r.italic = True
        return p

    def figure(self, png, number, captext, width_cm=11.5, *, folder=None):
        p = self.doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(8); p.paragraph_format.space_after = Pt(2)
        p.add_run().add_picture(os.path.join(folder or FIG, png), width=Cm(width_cm))
        c = self.doc.add_paragraph(style="Caption"); c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        c.add_run(f"Figure {self.n}-{number}  {captext}")

    def photo(self, png, number, captext, width_cm=11.5):
        """A photographic figure loaded from thesis/photos/ (real hardware photos).
        Same caption numbering as figure(); kept separate only so the sources live in
        their own folder and are easy for the author to drop in / replace."""
        self.figure(png, number, captext, width_cm=width_cm, folder=PHOTOS)

    # ── equations & algorithms ────────────────────────────────────────────────
    def _mathrun(self, p, txt, italic):
        r = p.add_run(txt)
        r.font.name = MATH; r.font.size = Pt(12); r.font.italic = italic
        rpr = r._element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts"); rpr.insert(0, rfonts)
        rfonts.set(qn("w:eastAsia"), MATH)
        return r

    def equation(self, number, parts, *, note=None, label=True):
        """A numbered display equation. `parts` is a plain string, or a list of
        (text, italic) segments so variables can be italic and operators upright. The
        equation is centred in Cambria Math and the number "(chapter-number)" is
        right-aligned via tab stops. `note` renders an optional "where ..." line below."""
        p = self.doc.add_paragraph()
        pf = p.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.space_before = Pt(8); pf.space_after = Pt(4)
        pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
        pf.tab_stops.add_tab_stop(Cm(self.content_cm / 2), WD_TAB_ALIGNMENT.CENTER)
        pf.tab_stops.add_tab_stop(Cm(self.content_cm), WD_TAB_ALIGNMENT.RIGHT)
        p.add_run("\t")
        if isinstance(parts, str):
            parts = [(parts, False)]
        for txt, italic in parts:
            self._mathrun(p, txt, italic)
        if label:
            r = p.add_run(f"\t({self.n}-{number})")
            r.font.name = BODY; r.font.size = Pt(12)
        if note:
            q = self.doc.add_paragraph()
            q.paragraph_format.left_indent = Cm(0.8)
            q.paragraph_format.space_before = Pt(0); q.paragraph_format.space_after = Pt(6)
            q.paragraph_format.line_spacing = 1.15
            rn = q.add_run(note); rn.font.size = Pt(10.5); rn.font.name = BODY
        return p

    def algorithm(self, number, title, lines, *, keywords=None):
        """A numbered pseudocode block: line-numbered steps in a bordered, lightly
        tinted box, with control-flow keywords in bold. Leading spaces in each line are
        preserved as indentation. Deliberately proportional (not monospace) so it reads
        as pseudocode, distinct from the Python code listings."""
        kw = keywords or ALGO_KEYWORDS
        cap = self.doc.add_paragraph(style="Caption"); cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
        cap.paragraph_format.space_before = Pt(8); cap.paragraph_format.space_after = Pt(2)
        cap.add_run(f"Algorithm {self.n}-{number}  {title}")
        p = self.doc.add_paragraph()
        pPr = p._p.get_or_add_pPr()
        pbdr = OxmlElement("w:pBdr")
        for edge in ("top", "left", "bottom", "right"):
            pbdr.append(_el(edge, val="single", sz="4", space="6", color="C8C8C8"))
        pPr.append(pbdr)
        pPr.append(_el("shd", val="clear", color="auto", fill="FBF8F1"))
        pf = p.paragraph_format
        pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
        pf.left_indent = Cm(0.2); pf.space_before = Pt(2); pf.space_after = Pt(10)
        width = len(str(len(lines)))
        for i, ln in enumerate(lines):
            stripped = ln.lstrip(" ")
            indent = len(ln) - len(stripped)
            rn = p.add_run(f"{i + 1:>{width}}  ")
            rn.font.name = "Consolas"; rn.font.size = Pt(8)
            rn.font.color.rgb = RGBColor(0x99, 0x99, 0x99)
            if indent:
                ri = p.add_run(" " * indent); ri.font.name = BODY; ri.font.size = Pt(10.5)
            for tok in re.split(r"(\s+)", stripped):
                if not tok:
                    continue
                r = p.add_run(tok); r.font.name = BODY; r.font.size = Pt(10.5)
                if tok.strip().rstrip(":").lower() in kw:
                    r.bold = True
            if i < len(lines) - 1:
                p.add_run().add_break()
        return p

    def code(self, number, caption, lines):
        """A numbered code listing: monospace, lightly shaded and bordered, single block."""
        cap = self.doc.add_paragraph(style="Caption"); cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
        cap.paragraph_format.space_before = Pt(8); cap.paragraph_format.space_after = Pt(2)
        cap.add_run(f"Listing {self.n}-{number}  {caption}")
        p = self.doc.add_paragraph()
        pPr = p._p.get_or_add_pPr()
        pbdr = OxmlElement("w:pBdr")
        for edge in ("top", "left", "bottom", "right"):
            pbdr.append(_el(edge, val="single", sz="4", space="6", color="C8C8C8"))
        pPr.append(pbdr)
        pPr.append(_el("shd", val="clear", color="auto", fill="F5F5F5"))
        pf = p.paragraph_format
        pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
        pf.left_indent = Cm(0.2); pf.space_before = Pt(2); pf.space_after = Pt(10)
        for i, ln in enumerate(lines):
            r = p.add_run(ln if ln else " ")
            r.font.name = "Consolas"; r.font.size = Pt(9)
            if i < len(lines) - 1:
                r.add_break()
        return p

    def _shade(self, cell, fill):
        cell._tc.get_or_add_tcPr().append(
            _el("shd", val="clear", color="auto", fill=fill))

    def _cell(self, cell, text, *, bold=False, size=9, align="left", fill=None):
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = {"left": WD_ALIGN_PARAGRAPH.LEFT,
                       "center": WD_ALIGN_PARAGRAPH.CENTER}[align]
        p.paragraph_format.space_after = Pt(1); p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        r = p.add_run(text); r.bold = bold; r.font.size = Pt(size); r.font.name = BODY
        if fill:
            self._shade(cell, fill)
        tcPr = cell._tc.get_or_add_tcPr()
        for tag, val in (("top", "40"), ("bottom", "40"), ("left", "60"), ("right", "60")):
            m = OxmlElement("w:tcMar"); m.append(_el(tag, w=val, type="dxa")); tcPr.append(m)

    def table(self, number, captext, headers, rows, widths_cm, *, body_size=9,
              hdr_size=9, zebra=True, center_data_from=1):
        c = self.doc.add_paragraph(style="Caption"); c.alignment = WD_ALIGN_PARAGRAPH.LEFT
        c.paragraph_format.space_before = Pt(8); c.paragraph_format.space_after = Pt(3)
        c.add_run(f"Table {self.n}-{number}  {captext}")
        t = self.doc.add_table(rows=1, cols=len(headers))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER; t.autofit = False
        tblPr = t._tbl.tblPr
        tblPr.append(_el("tblLayout", type="fixed"))
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            borders.append(_el(edge, val="single", sz="4", space="0", color="9DB7CE"))
        tblPr.append(borders)
        hdr = t.rows[0].cells
        for i, htxt in enumerate(headers):
            al = "left" if i < center_data_from else "center"
            self._cell(hdr[i], htxt, bold=True, size=hdr_size, align=al, fill=HDR_FILL)
        for ri, row in enumerate(rows):
            cells = t.add_row().cells
            fill = ALT_FILL if (zebra and ri % 2 == 1) else None
            for i, val in enumerate(row):
                al = "left" if i < center_data_from else "center"
                self._cell(cells[i], val, bold=(i == 0 and center_data_from > 0),
                           size=body_size, align=al, fill=fill)
        for i, w in enumerate(widths_cm):
            for r in t.rows:
                r.cells[i].width = Cm(w)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)
        return t

    def references(self, refs, *, heading="REFERENCES"):
        self.doc.add_heading(heading, level=1)
        for entry in refs:
            text, flagged = entry if isinstance(entry, tuple) else (entry, False)
            p = self.doc.add_paragraph(style="List Paragraph")
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.left_indent = Cm(1.0)
            p.paragraph_format.first_line_indent = Cm(-1.0)
            p.paragraph_format.space_after = Pt(6)
            r = p.add_run(text); r.font.size = Pt(12); r.font.name = BODY
            if flagged:
                r.font.highlight_color = 7  # yellow: verify (not in papers/ folder)

    def save(self, path):
        self.doc.save(path)
        return path
