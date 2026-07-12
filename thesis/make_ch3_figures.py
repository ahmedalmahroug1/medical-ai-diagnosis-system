# -*- coding: utf-8 -*-
"""
thesis/make_ch3_figures.py
--------------------------
Chapter-3 (System Design) figures, rendered as crisp PNGs (Pillow). Grounded in the actual
codebase: blackboard tiers, layered architecture, per-turn orchestration, router/peer paths,
the diagnosis milestone DAG, and the Concierge <-> CDSS engine.
Run:  python thesis/make_ch3_figures.py
"""
from __future__ import annotations
import math
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "figures")
os.makedirs(OUT, exist_ok=True)
S = 2

BG = "#FFFFFF"
BOX = "#D6E4F0"; BOX_EDGE = "#2E6DA4"
ACCENT = "#E2EFDA"; ACCENT_EDGE = "#548235"
SIDE = "#FCE4D6"; SIDE_EDGE = "#C55A11"
GREY = "#EDEDED"; GREY_EDGE = "#888888"
PURPLE = "#E6E0EC"; PURPLE_EDGE = "#7B5EA7"
TEXT = "#1A1A1A"; ARROW = "#5A5A5A"
FONT_PATH = "C:/Windows/Fonts/arial.ttf"; FONT_BOLD = "C:/Windows/Fonts/arialbd.ttf"


def font(size, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_PATH, size * S)


def _wrap(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def box(draw, cx, cy, w, h, text, fill=BOX, edge=BOX_EDGE, fsize=20, bold=True, radius=12,
        tcolor=TEXT):
    x0, y0 = (cx - w / 2) * S, (cy - h / 2) * S
    x1, y1 = (cx + w / 2) * S, (cy + h / 2) * S
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius * S, fill=fill, outline=edge,
                           width=2 * S)
    if text:
        fnt = font(fsize, bold)
        lines = _wrap(draw, text, fnt, (w - 14) * S)
        asc, desc = fnt.getmetrics(); lh = asc + desc
        ty = cy * S - lh * len(lines) / 2
        for ln in lines:
            tw = draw.textlength(ln, font=fnt)
            draw.text((cx * S - tw / 2, ty), ln, font=fnt, fill=tcolor); ty += lh


def container(draw, cx, cy, w, h, label, edge="#999999", radius=14, fill=None):
    x0, y0 = (cx - w / 2) * S, (cy - h / 2) * S
    x1, y1 = (cx + w / 2) * S, (cy + h / 2) * S
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius * S, outline=edge, width=2 * S,
                           fill=fill)
    if label:
        fnt = font(15, True)
        draw.text((x0 + 10 * S, y0 + 7 * S), label, font=fnt, fill="#555555")


def label(draw, x, y, text, size=15, color="#666666", bold=False, anchor="lt"):
    fnt = font(size, bold)
    tw = draw.textlength(text, font=fnt)
    if anchor == "mt":
        x = x - tw / (2 * S)
    draw.text((x * S, y * S), text, font=fnt, fill=color)


def arrow(draw, x0, y0, x1, y1, width=3, color=ARROW, head=9):
    draw.line([x0 * S, y0 * S, x1 * S, y1 * S], fill=color, width=width * S)
    ang = math.atan2((y1 - y0), (x1 - x0))
    for da in (math.radians(150), math.radians(-150)):
        draw.line([x1 * S, y1 * S, (x1 + head * math.cos(ang + da)) * S,
                   (y1 + head * math.sin(ang + da)) * S], fill=color, width=width * S)


def elbow(draw, pts, color=ARROW, width=3, arrow_end=True):
    for i in range(len(pts) - 1):
        draw.line([pts[i][0] * S, pts[i][1] * S, pts[i + 1][0] * S, pts[i + 1][1] * S],
                  fill=color, width=width * S)
    if arrow_end:
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
        arrow(draw, x0, y0, x1, y1, width=width, color=color)


def canvas(w, h):
    img = Image.new("RGB", (w * S, h * S), BG)
    return img, ImageDraw.Draw(img)


def save(img, name):
    img.save(os.path.join(OUT, name)); print("wrote", name, img.size)


# ── Figure 3-1: Layered architecture ─────────────────────────────────────────
def fig3_1():
    W, H = 780, 600
    img, d = canvas(W, H)
    cx = 300
    box(d, cx, 40, 360, 46, "Patient  (Arabic / English)", fill=GREY, edge=GREY_EDGE, fsize=18)
    arrow(d, cx, 64, cx, 88)
    box(d, cx, 112, 420, 52, "Concierge — bilingual LLM conversation owner",
        fill=PURPLE, edge=PURPLE_EDGE, fsize=17)
    arrow(d, cx, 139, cx, 168)
    label(d, cx + 215, 128, "ReasoningFacade", size=13, color="#7B5EA7", bold=True)
    # CDSS reasoning engine container
    container(d, cx, 308, 480, 280, "CDSS reasoning engine", edge="#2E6DA4")
    box(d, cx, 228, 400, 44, "Orchestration  +  Router (peer-path contract)", fsize=16)
    arrow(d, cx, 251, cx, 276)
    box(d, 170, 308, 140, 46, "Diagnosis path", fill=ACCENT, edge=ACCENT_EDGE, fsize=15)
    box(d, 300, 308, 130, 46, "Treatment path", fill=ACCENT, edge=ACCENT_EDGE, fsize=14)
    box(d, 432, 308, 150, 46, "Lab-review path", fill=ACCENT, edge=ACCENT_EDGE, fsize=15)
    arrow(d, cx, 332, cx, 362)
    box(d, cx, 396, 440, 48, "Diagnosis Milestone — parallel evidence DAG", fsize=16)
    # cross-cutting services (sidebar)
    container(d, 670, 312, 160, 270, "Shared services", edge="#888888")
    box(d, 670, 238, 130, 52, "LLM Gateway\n(FAST / REASONING)", fill=SIDE, edge=SIDE_EDGE,
        fsize=13)
    box(d, 670, 312, 130, 48, "Parallel Task\nExecutor", fill=SIDE, edge=SIDE_EDGE, fsize=13)
    box(d, 670, 384, 130, 48, "Safety Guard\n(documented)", fill=SIDE, edge=SIDE_EDGE, fsize=13)
    # blackboard + persistence
    arrow(d, cx, 451, cx, 478)
    box(d, cx, 504, 480, 48,
        "Blackboard:  PatientRecord · VisitState · SessionState", fsize=15)
    arrow(d, cx, 528, cx, 552)
    box(d, cx, 570, 260, 38, "Persistence  (SQLite)", fill=GREY, edge=GREY_EDGE, fsize=15)
    save(img, "fig3_1_layers.png")


# ── Figure 3-2: Blackboard three tiers by lifetime ───────────────────────────
def fig3_2():
    W, H = 760, 360
    img, d = canvas(W, H)
    container(d, 380, 200, 720, 250, "ConsultationState  (one bundle per turn)", edge="#2E6DA4")
    y = 175
    box(d, 175, 120, 210, 48, "PatientRecord", fill=ACCENT, edge=ACCENT_EDGE, fsize=17)
    label(d, 175, 150, "permanent", size=13, color="#548235", bold=True, anchor="mt")
    box(d, 175, 250, 210, 150, "demographics\nchronic conditions\nmedications · allergies\n"
        "past diagnoses\nvisit history", fill="#F3F8EF", edge=ACCENT_EDGE, fsize=13, bold=False)
    box(d, 380, 120, 210, 48, "VisitState", fsize=17)
    label(d, 380, 150, "per encounter", size=13, color="#2E6DA4", bold=True, anchor="mt")
    box(d, 380, 250, 210, 150, "chief complaint\ndifferential\nrecommended tests\nlab results\n"
        "evidence · working\ndiagnosis · report", fill="#F2F7FB", edge=BOX_EDGE, fsize=13,
        bold=False)
    box(d, 585, 120, 210, 48, "SessionState", fill=SIDE, edge=SIDE_EDGE, fsize=17)
    label(d, 585, 150, "per chat session", size=13, color="#C55A11", bold=True, anchor="mt")
    box(d, 585, 250, 210, 150, "transcript\nphase · active route\ninterview iterations\n"
        "last safety result\nlanguage", fill="#FDF1EA", edge=SIDE_EDGE, fsize=13, bold=False)
    save(img, "fig3_2_blackboard.png")


# ── Figure 3-3: Per-turn orchestration flow ──────────────────────────────────
def fig3_3():
    W, H = 770, 500
    img, d = canvas(W, H)
    cx = 270
    box(d, cx, 40, 260, 46, "Patient turn (text)", fill=GREY, edge=GREY_EDGE, fsize=16)
    arrow(d, cx, 63, cx, 88)
    box(d, cx, 112, 260, 46, "Load blackboard", fsize=16)
    arrow(d, cx, 135, cx, 160)
    box(d, cx, 184, 260, 46, "Safety Guard  (red-flag check)", fill=SIDE, edge=SIDE_EDGE,
        fsize=15)
    # branch: escalation
    box(d, 615, 184, 210, 60, "Red flag →\nbypass router,\nreturn escalation", fill="#F8D7DA",
        edge="#B02A37", fsize=14)
    arrow(d, 400, 184, 508, 184, color="#B02A37")
    label(d, 415, 162, "emergency", size=12, color="#B02A37", bold=True)
    arrow(d, cx, 207, cx, 232)
    label(d, cx + 135, 218, "routine", size=12, color="#548235", bold=True)
    box(d, cx, 256, 260, 46, "Router → classify / continue", fsize=15)
    arrow(d, cx, 279, cx, 304)
    box(d, cx, 328, 260, 46, "Path.handle  → reply + transition", fill=ACCENT, edge=ACCENT_EDGE,
        fsize=15)
    arrow(d, cx, 351, cx, 376)
    box(d, cx, 400, 260, 46, "Append patient + reply to transcript", fsize=14)
    arrow(d, cx, 423, cx, 448)
    box(d, cx, 472, 260, 46, "Persist all three tiers", fill=GREY, edge=GREY_EDGE, fsize=15)
    # escalation rejoins output
    elbow(d, [(615, 214), (615, 472), (400, 472)], color="#B02A37")
    save(img, "fig3_3_orchestration.png")


# ── Figure 3-4: Router and peer paths ────────────────────────────────────────
def fig3_4():
    W, H = 760, 360
    img, d = canvas(W, H)
    box(d, 150, 80, 200, 50, "Turn classifier\n(FAST LLM)", fill=SIDE, edge=SIDE_EDGE, fsize=15)
    arrow(d, 250, 80, 300, 80)
    box(d, 390, 80, 180, 52, "Router\n(single authority)", fill=PURPLE, edge=PURPLE_EDGE,
        fsize=16)
    # peers (built paths in green; future peers grouped in grey)
    peers = [("Diagnosis", 130, 130, True), ("Treatment", 290, 130, True),
             ("Lab-review", 450, 140, True),
             ("Q&A · Follow-up\n(future peers)", 645, 190, False)]
    for name, x, w, built in peers:
        fill, edge = (ACCENT, ACCENT_EDGE) if built else (GREY, GREY_EDGE)
        box(d, x, 230, w, 48, name, fill=fill, edge=edge, fsize=14)
        elbow(d, [(390, 106), (390, 175), (x, 175), (x, 206)])
    label(d, 500, 130, "registry of peers — no privileged root", size=13, color="#666666")
    box(d, 390, 315, 540, 40, "Transition request:  STAY  ·  SWITCH(route)  ·  SUSPEND(route)",
        fill="#F2F7FB", edge=BOX_EDGE, fsize=14)
    elbow(d, [(130, 254), (130, 295), (150, 295)], color="#999999")
    label(d, 70, 300, "via blackboard", size=12, color="#999999")
    save(img, "fig3_4_router.png")


# ── Figure 3-5: Diagnosis milestone DAG ──────────────────────────────────────
def fig3_5():
    W, H = 840, 640
    img, d = canvas(W, H)
    sx = 460
    box(d, sx, 45, 230, 48, "differential", fill=ACCENT, edge=ACCENT_EDGE, fsize=18)
    # row 1: four direct children of differential, via a single bus at y=105
    kb_x, ms_x, qp_x, tr_x = 130, 300, 460, 720
    d.line([sx * S, 69 * S, sx * S, 105 * S], fill=ARROW, width=3 * S)
    d.line([kb_x * S, 105 * S, tr_x * S, 105 * S], fill=ARROW, width=3 * S)
    for x in (kb_x, ms_x, qp_x, tr_x):
        arrow(d, x, 105, x, 127)
    box(d, kb_x, 150, 160, 46, "kb_rerank", fill=SIDE, edge=SIDE_EDGE, fsize=15)
    box(d, ms_x, 150, 160, 46, "med_safety", fsize=15)
    box(d, qp_x, 150, 170, 46, "query_plan", fsize=15)
    box(d, tr_x, 150, 160, 46, "test_rec", fsize=15)
    # row 2: evidence sources from query_plan (bus at y=210)
    sa_x, sb_x = 380, 560
    d.line([qp_x * S, 173 * S, qp_x * S, 210 * S], fill=ARROW, width=3 * S)
    d.line([sa_x * S, 210 * S, sb_x * S, 210 * S], fill=ARROW, width=3 * S)
    for x in (sa_x, sb_x):
        arrow(d, x, 210, x, 227)
    box(d, sa_x, 250, 150, 46, "evidence:\nsource A", fsize=13)
    box(d, sb_x, 250, 150, 46, "evidence:\nsource B", fsize=13)
    label(d, 640, 240, "optional deps", size=12, color="#999999")
    # sources -> appraise (bus at y=312)
    box(d, sx, 350, 230, 46, "evidence_appraise", fsize=15)
    for x in (sa_x, sb_x):
        d.line([x * S, 273 * S, x * S, 312 * S], fill=ARROW, width=3 * S)
    d.line([sa_x * S, 312 * S, sb_x * S, 312 * S], fill=ARROW, width=3 * S)
    arrow(d, sx, 312, sx, 327)
    # appraise -> synthesis -> working_diagnosis (center spine)
    box(d, sx, 425, 230, 46, "evidence_synthesis", fsize=15)
    arrow(d, sx, 373, sx, 402)
    box(d, sx, 520, 300, 50, "working_diagnosis", fill=ACCENT, edge=ACCENT_EDGE, fsize=17)
    arrow(d, sx, 448, sx, 495)
    # med_safety -> working_diagnosis (down left, into top-left)
    elbow(d, [(ms_x, 173), (ms_x, 498), (sx - 110, 498), (sx - 110, 502)])
    # kb_rerank -> working_diagnosis (far-left rail into left edge)
    elbow(d, [(kb_x, 173), (kb_x, 520), (sx - 152, 520)])
    # test_rec -> working_diagnosis (optional, right rail into right edge)
    elbow(d, [(tr_x, 173), (tr_x, 520), (sx + 152, 520)])
    label(d, tr_x - 70, 500, "optional", size=11, color="#999999")
    # working_diagnosis -> report
    arrow(d, sx, 545, sx, 575)
    box(d, sx, 600, 220, 46, "report  (PENDING_APPROVAL)", fill=SIDE, edge=SIDE_EDGE, fsize=14)
    # legend
    label(d, 30, 628, "green = load-bearing roots / outputs      orange = additive / "
          "deterministic      blue = evidence (RAG)", size=12, color="#777777")
    save(img, "fig3_5_milestone.png")


# ── Figure 3-6: Concierge <-> CDSS reasoning engine ──────────────────────────
def fig3_6():
    W, H = 780, 430
    img, d = canvas(W, H)
    # concierge side
    container(d, 200, 210, 330, 330, "Concierge (conversation owner)", edge=PURPLE_EDGE)
    box(d, 200, 90, 250, 44, "Identify patient · language", fill=PURPLE, edge=PURPLE_EDGE,
        fsize=14)
    box(d, 200, 160, 250, 44, "Interview · build ClinicalPicture", fill=PURPLE, edge=PURPLE_EDGE,
        fsize=14)
    box(d, 200, 230, 250, 44, "Concierge completeness check", fill=PURPLE, edge=PURPLE_EDGE,
        fsize=14)
    box(d, 200, 320, 250, 44, "Present result (bilingual)", fill=PURPLE, edge=PURPLE_EDGE,
        fsize=14)
    arrow(d, 200, 112, 200, 138); arrow(d, 200, 182, 200, 208)
    # engine side
    container(d, 590, 210, 320, 330, "CDSS reasoning engine", edge=BOX_EDGE)
    box(d, 590, 110, 250, 60, "ReasoningFacade.assess()\ndifferential · next question ·\n"
        "sufficiency + confidence", fsize=13)
    box(d, 590, 250, 250, 56, "finalize() → Milestone DAG\nworking diagnosis · report ·\ntests",
        fill=ACCENT, edge=ACCENT_EDGE, fsize=13)
    # shared sufficiency gate
    box(d, 395, 230, 120, 70, "shared\nsufficiency\ngate", fill="#FFF2CC", edge="#BF9000",
        fsize=13)
    arrow(d, 325, 230, 335, 230)
    arrow(d, 455, 230, 465, 250)
    # interactions
    arrow(d, 325, 160, 465, 130); label(d, 333, 108, "picture →", size=12, color="#666666")
    elbow(d, [(465, 260), (340, 260), (340, 320), (325, 320)], arrow_end=True)
    label(d, 348, 345, "← working diagnosis", size=12, color="#548235", bold=True)
    save(img, "fig3_6_concierge.png")


if __name__ == "__main__":
    fig3_1(); fig3_2(); fig3_3(); fig3_4(); fig3_5(); fig3_6()
    print("done")
