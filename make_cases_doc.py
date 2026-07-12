"""
make_cases_doc.py
-----------------
ينشئ ملف Word (.docx) يحتوي على تفاصيل الـ 108 حالة من DDXPlus.
لا يحتاج مكتبات خارجية — يبني الـ XML مباشرة.
"""
import sys, zipfile, textwrap, html
sys.path.insert(0, ".")

from collections import defaultdict
from app.evaluation.benchmarks import load_ddxplus

# ── Load vignettes ────────────────────────────────────────────────────────────
vigs = load_ddxplus("ddxplus", per_pathology=3, seed=0, non_emergent_only=True)
groups = defaultdict(list)
for v in vigs:
    groups[v.expected_condition].append(v)

diseases = sorted(groups.keys())

# ── XML helpers ───────────────────────────────────────────────────────────────
NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'

def esc(s): return html.escape(str(s or ""), quote=False)

def para(text, style="Normal", bold=False, size=None, color=None, space_before=0, space_after=120):
    sz = f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>' if size else ""
    cl = f'<w:color w:val="{color}"/>' if color else ""
    bd = "<w:b/><w:bCs/>" if bold else ""
    rpr = f"<w:rPr>{bd}{sz}{cl}</w:rPr>" if (bold or size or color) else ""
    ppr = (f'<w:pPr><w:pStyle w:val="{style}"/>'
           f'<w:spacing w:before="{space_before}" w:after="{space_after}"/></w:pPr>')
    return f'<w:p>{ppr}<w:r>{rpr}<w:t xml:space="preserve">{esc(text)}</w:t></w:r></w:p>'

def page_break():
    return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'

def table_row(cells, header=False, shading=None):
    tcs = []
    width = 8800 // len(cells)
    for cell in cells:
        bd = "<w:b/><w:bCs/>" if header else ""
        sh = (f'<w:shd w:val="clear" w:color="auto" w:fill="{shading}"/>' if shading else "")
        tcs.append(
            f'<w:tc>'
            f'<w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{sh}'
            f'<w:tcBorders>'
            f'<w:top w:val="single" w:sz="4" w:color="CCCCCC"/>'
            f'<w:bottom w:val="single" w:sz="4" w:color="CCCCCC"/>'
            f'<w:left w:val="single" w:sz="4" w:color="CCCCCC"/>'
            f'<w:right w:val="single" w:sz="4" w:color="CCCCCC"/>'
            f'</w:tcBorders></w:tcPr>'
            f'<w:p><w:pPr><w:spacing w:before="60" w:after="60"/></w:pPr>'
            f'<w:r><w:rPr>{bd}<w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr>'
            f'<w:t xml:space="preserve">{esc(cell)}</w:t></w:r></w:p>'
            f'</w:tc>'
        )
    tr_props = "<w:trPr><w:tblHeader/></w:trPr>" if header else ""
    return f"<w:tr>{tr_props}{''.join(tcs)}</w:tr>"

def make_table(rows):
    return (
        f'<w:tbl>'
        f'<w:tblPr>'
        f'<w:tblW w:w="8800" w:type="dxa"/>'
        f'<w:tblBorders>'
        f'<w:insideH w:val="single" w:sz="4" w:color="CCCCCC"/>'
        f'<w:insideV w:val="single" w:sz="4" w:color="CCCCCC"/>'
        f'</w:tblBorders>'
        f'</w:tblPr>'
        + "".join(rows) +
        f'</w:tbl>'
    )

# ── Build document body ────────────────────────────────────────────────────────
body_parts = []

# Title page
body_parts.append(para("", space_after=400))
body_parts.append(para("DDXPlus Evaluation Dataset", bold=True, size=40, color="1F3864", space_before=200, space_after=200))
body_parts.append(para("108 Clinical Vignettes — 36 Pathologies × 3 Cases Each", size=24, color="444444", space_after=100))
body_parts.append(para("per_pathology=3 | seed=0 | non_emergent_only=True", size=20, color="888888", space_after=400))
body_parts.append(para(f"Total diseases: {len(diseases)}", size=22, color="333333"))
body_parts.append(para(f"Total vignettes: {len(vigs)}", size=22, color="333333"))
body_parts.append(page_break())

# Index table
body_parts.append(para("Disease Index", bold=True, size=28, color="1F3864", space_after=120))
idx_rows = [table_row(["#", "Disease", "Cases"], header=True, shading="1F3864".replace("1F3864","2E4D7B"))]
for i, d in enumerate(diseases, 1):
    sh = "F5F8FF" if i % 2 == 0 else "FFFFFF"
    idx_rows.append(table_row([str(i), d, str(len(groups[d]))], shading=sh))
body_parts.append(make_table(idx_rows))
body_parts.append(page_break())

# Cases by disease
for d_idx, disease in enumerate(diseases, 1):
    cases = groups[disease]
    # Disease header
    body_parts.append(para(f"{d_idx}. {disease}", bold=True, size=30, color="1F3864",
                           space_before=200, space_after=80))
    body_parts.append(para(f"{len(cases)} vignette(s)", size=18, color="666666", space_after=160))

    for c_idx, v in enumerate(cases, 1):
        # Case subheader
        body_parts.append(para(f"Case {c_idx} — {v.id}", bold=True, size=22, color="2E4D7B",
                               space_before=120, space_after=60))

        # Demographics row
        age_str = f"{v.age} years old" if v.age is not None else "Age unknown"
        sex_str = v.sex.value.capitalize()
        chronic = ", ".join(v.chronic_conditions) if v.chronic_conditions else "None"
        body_parts.append(para(f"Demographics: {age_str} | {sex_str} | Chronic: {chronic}",
                               size=18, color="555555", space_after=60))

        # Chief complaint
        body_parts.append(para("Chief Complaint:", bold=True, size=18, space_after=40))
        cc = v.chief_complaint.strip()
        body_parts.append(para(cc, size=18, color="333333", space_after=80))

        # Case description
        if v.case_description:
            body_parts.append(para("Case Description (Patient Context):", bold=True, size=18, space_after=40))
            desc = v.case_description.strip()
            # Remove the boilerplate opener
            for prefix in ["You are describing your situation to a doctor. Here is what is true about you:",
                           "Here is what is true about you:"]:
                if prefix in desc:
                    desc = desc[desc.index(prefix)+len(prefix):].strip()
            body_parts.append(para(desc, size=18, color="444444", space_after=100))

    if d_idx < len(diseases):
        body_parts.append(page_break())

# ── Assemble document XML ─────────────────────────────────────────────────────
doc_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:wpc="http://schemas.microsoft.com/office/word/2010/wordprocessingCanvas"
  xmlns:cx="http://schemas.microsoft.com/office/drawing/2014/chartex"
  xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"
  xmlns:aink="http://schemas.microsoft.com/office/drawing/2016/ink"
  xmlns:am3d="http://schemas.microsoft.com/office/drawing/2017/model3d"
  xmlns:o="urn:schemas-microsoft-com:office:office"
  xmlns:oel="http://schemas.microsoft.com/office/2019/extlst"
  xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
  xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"
  xmlns:v="urn:schemas-microsoft-com:vml"
  xmlns:wp14="http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing"
  xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
  xmlns:w10="urn:schemas-microsoft-com:office:word"
  xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
  xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml"
  xmlns:w15="http://schemas.microsoft.com/office/word/2012/wordml"
  xmlns:w16cex="http://schemas.microsoft.com/office/word/2018/wordml/cex"
  xmlns:w16cid="http://schemas.microsoft.com/office/word/2016/wordml/cid"
  xmlns:w16="http://schemas.microsoft.com/office/word/2018/wordml"
  xmlns:w16sdtdh="http://schemas.microsoft.com/office/word/2020/wordml/sdtdatahash"
  xmlns:w16se="http://schemas.microsoft.com/office/word/2015/wordml/symex"
  xmlns:wpg="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup"
  xmlns:wpi="http://schemas.microsoft.com/office/word/2010/wordprocessingInk"
  xmlns:wne="http://schemas.microsoft.com/office/word/2006/wordml"
  xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"
  mc:Ignorable="w14 w15 w16se w16cid w16 w16cex w16sdtdh wp14">
  <w:body>
    {''.join(body_parts)}
    <w:sectPr>
      <w:pgSz w:w="12240" w:h="15840"/>
      <w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080"
               w:header="720" w:footer="720" w:gutter="0"/>
    </w:sectPr>
  </w:body>
</w:document>"""

# ── Minimal DOCX structure ────────────────────────────────────────────────────
content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml"
    ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""

rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1"
    Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
    Target="word/document.xml"/>
</Relationships>"""

word_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
</Relationships>"""

out_path = "DDXPlus_Cases_Document.docx"
with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
    zf.writestr("[Content_Types].xml", content_types)
    zf.writestr("_rels/.rels", rels)
    zf.writestr("word/_rels/document.xml.rels", word_rels)
    zf.writestr("word/document.xml", doc_xml.encode("utf-8"))

print(f"Done: {out_path}")
print(f"  {len(vigs)} vignettes | {len(diseases)} diseases")
