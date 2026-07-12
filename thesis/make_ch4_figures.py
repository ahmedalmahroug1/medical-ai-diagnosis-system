# -*- coding: utf-8 -*-
"""
thesis/make_ch4_figures.py
--------------------------
Chapter-4 (Implementation) figures: the app/ package structure and the streamed-turn sequence.
Run:  python thesis/make_ch4_figures.py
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
PURPLE = "#E6E0EC"; PURPLE_EDGE = "#7B5EA7"
GREY = "#EDEDED"; GREY_EDGE = "#888888"
TEXT = "#1A1A1A"; ARROW = "#5A5A5A"
FONT_PATH = "C:/Windows/Fonts/arial.ttf"; FONT_BOLD = "C:/Windows/Fonts/arialbd.ttf"
FONT_MONO = "C:/Windows/Fonts/consola.ttf"


def font(size, bold=False, mono=False):
    return ImageFont.truetype(FONT_MONO if mono else (FONT_BOLD if bold else FONT_PATH), size * S)


def canvas(w, h):
    img = Image.new("RGB", (w * S, h * S), BG)
    return img, ImageDraw.Draw(img)


def save(img, name):
    img.save(os.path.join(OUT, name)); print("wrote", name, img.size)


def arrow(draw, x0, y0, x1, y1, width=3, color=ARROW, head=8):
    draw.line([x0 * S, y0 * S, x1 * S, y1 * S], fill=color, width=width * S)
    ang = math.atan2((y1 - y0), (x1 - x0))
    for da in (math.radians(150), math.radians(-150)):
        draw.line([x1 * S, y1 * S, (x1 + head * math.cos(ang + da)) * S,
                   (y1 + head * math.sin(ang + da)) * S], fill=color, width=width * S)


def label(draw, x, y, text, size=13, color="#555555", bold=False, mono=False, center=False):
    fnt = font(size, bold, mono)
    if center:
        x = x - draw.textlength(text, font=fnt) / (2 * S)
    draw.text((x * S, y * S), text, font=fnt, fill=color)


def container(draw, cx, cy, w, h, lbl, edge="#999999", radius=12):
    x0, y0 = (cx - w / 2) * S, (cy - h / 2) * S
    x1, y1 = (cx + w / 2) * S, (cy + h / 2) * S
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius * S, outline=edge, width=2 * S)
    if lbl:
        draw.text((x0 + 10 * S, y0 + 6 * S), lbl, font=font(14, True), fill="#777777")


def pkg(draw, cx, cy, w, h, title, modules, fill=BOX, edge=BOX_EDGE):
    x0, y0 = (cx - w / 2) * S, (cy - h / 2) * S
    x1, y1 = (cx + w / 2) * S, (cy + h / 2) * S
    draw.rounded_rectangle([x0, y0, x1, y1], radius=10 * S, fill=fill, outline=edge, width=2 * S)
    tf = font(14, True)
    tw = draw.textlength(title, font=tf)
    draw.text((cx * S - tw / 2, (y0 + 7 * S)), title, font=tf, fill=TEXT)
    mf = font(11, mono=True)
    my = y0 + 30 * S
    for m in modules:
        mw = draw.textlength(m, font=mf)
        draw.text((cx * S - mw / 2, my), m, font=mf, fill="#444444"); my += 16 * S


# ── Figure 4-1: package structure ────────────────────────────────────────────
def fig4_1():
    W, H = 840, 540
    img, d = canvas(W, H)
    container(d, 420, 110, 800, 130, "Interface layer", edge=PURPLE_EDGE)
    pkg(d, 170, 118, 200, 84, "api", ["routes · app", "schemas"], PURPLE, PURPLE_EDGE)
    pkg(d, 420, 118, 240, 84, "concierge",
        ["agent · reasoning", "schemas · prompts · identity"], PURPLE, PURPLE_EDGE)
    pkg(d, 680, 118, 200, 84, "evaluation",
        ["benchmarks · metrics", "patient · harness"], PURPLE, PURPLE_EDGE)

    container(d, 420, 260, 800, 120, "Coordination layer", edge=ACCENT_EDGE)
    pkg(d, 170, 268, 200, 76, "orchestration", ["service"], ACCENT, ACCENT_EDGE)
    pkg(d, 420, 268, 240, 76, "routing", ["router · classifier", "contract"], ACCENT, ACCENT_EDGE)
    pkg(d, 680, 268, 200, 76, "paths",
        ["diagnosis · treatment", "lab_review"], ACCENT, ACCENT_EDGE)

    container(d, 420, 425, 820, 140, "Infrastructure layer", edge=BOX_EDGE)
    pkg(d, 105, 432, 140, 86, "core", ["state", "enums"], BOX, BOX_EDGE)
    pkg(d, 255, 432, 150, 86, "execution", ["executor"], BOX, BOX_EDGE)
    pkg(d, 432, 432, 185, 86, "llm",
        ["base · factory", "openai · ollama gw"], BOX, BOX_EDGE)
    pkg(d, 600, 432, 130, 86, "safety", ["guard", "rules"], BOX, BOX_EDGE)
    pkg(d, 748, 432, 155, 86, "persistence",
        ["store · database", "repositories"], BOX, BOX_EDGE)
    save(img, "fig4_1_packages.png")


# ── Figure 4-2: streamed-turn sequence ───────────────────────────────────────
def dashed_v(d, x, y0, y1, color="#C0C0C0"):
    y = y0
    while y < y1:
        d.line([x * S, y * S, x * S, min(y + 8, y1) * S], fill=color, width=1 * S)
        y += 14


def fig4_2():
    W, H = 910, 470
    img, d = canvas(W, H)
    lanes = [(110, "Client\n(web / robot)", GREY, GREY_EDGE),
             (330, "API route\n(/…/stream)", PURPLE, PURPLE_EDGE),
             (540, "Consultation\nService", ACCENT, ACCENT_EDGE),
             (720, "Guard · Router\n· Path · Gateway", BOX, BOX_EDGE)]
    for x, name, fill, edge in lanes:
        a, b = (x - 80) * S, (x + 80) * S
        d.rounded_rectangle([a, 25 * S, b, 70 * S], radius=10 * S, fill=fill, outline=edge,
                            width=2 * S)
        for i, ln in enumerate(name.split("\n")):
            f = font(13, True); tw = d.textlength(ln, font=f)
            d.text((x * S - tw / 2, (34 + i * 17) * S), ln, font=f, fill=TEXT)
        dashed_v(d, x, 72, 440)

    def msg(x0, x1, y, text, dashed=False, color=ARROW):
        if dashed:
            xx = min(x0, x1)
            while xx < max(x0, x1):
                d.line([xx * S, y * S, min(xx + 9, max(x0, x1)) * S, y * S], fill=color,
                       width=2 * S); xx += 15
            arrow(d, x1 + (4 if x1 < x0 else -4), y, x1, y, color=color, width=2)
        else:
            arrow(d, x0, y, x1, y, color=color, width=2)
        label(d, (x0 + x1) / 2, y - 18, text, size=12, color="#444444", center=True, mono=True)

    msg(110, 330, 110, "POST /messages/stream")
    msg(330, 540, 150, "send(session_id, message)")
    msg(540, 720, 195, "guard.check → route_turn")
    label(d, 720 + 84, 215, "path.handle()", size=11, color="#666666")
    d.line([(720 + 70) * S, 222 * S, (720 + 70) * S, 250 * S], fill=ARROW, width=2 * S)
    arrow(d, 720 + 70, 250, 720, 250, color=ARROW, width=2)
    msg(720, 540, 290, "gateway.stream_text →", dashed=True, color="#2E6DA4")
    msg(540, 330, 335, "text chunks", dashed=True, color="#2E6DA4")
    msg(330, 110, 380, "SSE token events", dashed=True, color="#2E6DA4")
    # persist self-call
    d.line([540 * S, 405 * S, 600 * S, 405 * S], fill=ARROW, width=2 * S)
    d.line([600 * S, 405 * S, 600 * S, 420 * S], fill=ARROW, width=2 * S)
    arrow(d, 600, 420, 540, 420, color=ARROW, width=2)
    label(d, 540, 393, "persist 3 tiers", size=11, color="#666666")
    save(img, "fig4_2_sequence.png")


def _fieldbox(d, cx, cy, w, h, title, fields, fill, edge):
    x0, y0 = (cx - w / 2) * S, (cy - h / 2) * S
    x1, y1 = (cx + w / 2) * S, (cy + h / 2) * S
    d.rounded_rectangle([x0, y0, x1, y1], radius=9 * S, fill=fill, outline=edge, width=2 * S)
    tf = font(13, True); tw = d.textlength(title, font=tf)
    d.text((cx * S - tw / 2, y0 + 7 * S), title, font=tf, fill=TEXT)
    d.line([x0 + 6 * S, y0 + 28 * S, x1 - 6 * S, y0 + 28 * S], fill=edge, width=1 * S)
    ff = font(10, mono=True); fy = y0 + 34 * S
    for ln in fields:
        d.text((x0 + 12 * S, fy), ln, font=ff, fill="#3A3A3A"); fy += 14 * S


# ── Figure 4-3: blackboard tiers (class view) ────────────────────────────────
def fig4_3():
    W, H = 900, 470
    img, d = canvas(W, H)
    _fieldbox(d, 450, 52, 360, 56, "ConsultationState  (one blackboard per turn)",
              ["patient · visit · session"], PURPLE, PURPLE_EDGE)
    tiers = [
        (175, "PatientRecord — permanent", BOX, BOX_EDGE,
         ["patient_id", "age · sex", "chronic_conditions[]", "medications[]",
          "allergies[]", "past_diagnoses[]", "visit_history[]"]),
        (450, "VisitState — per visit", ACCENT, ACCENT_EDGE,
         ["visit_id · route", "chief_complaint", "differential[]", "recommended_tests[]",
          "lab_results{}", "working_diagnosis", "report · prescriptions[]"]),
        (725, "SessionState — per session", SIDE, SIDE_EDGE,
         ["session_id", "language · phase", "active_route", "transcript[]",
          "interview_iterations", "last_safety"]),
    ]
    for cx, title, fill, edge, fields in tiers:
        _fieldbox(d, cx, 240, 250, 178, title, fields, fill, edge)
        arrow(d, cx, 80, cx, 147)
    _fieldbox(d, 450, 405, 820, 66, "Value objects (building blocks, validated on assignment)",
              ["Hypothesis · WorkingDiagnosis · RecommendedTest · EvidenceItem · "
               "Report · Prescription · Medication · Allergy · Message"], "#F4F4F4", GREY_EDGE)
    arrow(d, 320, 333, 415, 374); arrow(d, 580, 333, 485, 374)
    save(img, "fig4_3_blackboard.png")


# ── Figure 4-4: executor task lifecycle ──────────────────────────────────────
def _state(d, cx, cy, w, h, text, fill, edge):
    x0, y0 = (cx - w / 2) * S, (cy - h / 2) * S
    x1, y1 = (cx + w / 2) * S, (cy + h / 2) * S
    d.rounded_rectangle([x0, y0, x1, y1], radius=14 * S, fill=fill, outline=edge, width=2 * S)
    f = font(13, True); tw = d.textlength(text, font=f)
    d.text((cx * S - tw / 2, cy * S - 9 * S), text, font=f, fill=TEXT)


def fig4_4():
    W, H = 860, 380
    img, d = canvas(W, H)
    _state(d, 120, 190, 150, 50, "PENDING", GREY, GREY_EDGE)
    _state(d, 360, 110, 150, 50, "READY", BOX, BOX_EDGE)
    _state(d, 360, 285, 150, 50, "SKIPPED", "#F2DEDE", "#B05050")
    _state(d, 575, 110, 150, 50, "RUNNING", ACCENT, ACCENT_EDGE)
    _state(d, 780, 50, 120, 44, "OK", "#DDEBD6", "#548235")
    _state(d, 780, 110, 120, 44, "TIMEOUT", "#FCE8D0", SIDE_EDGE)
    _state(d, 780, 170, 120, 44, "FAILED", "#F2DEDE", "#B05050")
    arrow(d, 175, 175, 300, 125); label(d, 185, 120, "required deps OK", size=10, color="#666666")
    arrow(d, 175, 205, 300, 270); label(d, 180, 240, "a required dep did not", size=10,
                                        color="#666666")
    label(d, 180, 254, "succeed (cascades)", size=10, color="#666666")
    arrow(d, 435, 110, 500, 110); label(d, 437, 90, "launch", size=10, color="#666666")
    arrow(d, 650, 95, 720, 60); label(d, 648, 66, "returned", size=10, color="#666666")
    arrow(d, 650, 110, 720, 110)
    arrow(d, 650, 125, 720, 165); label(d, 648, 150, "raised", size=10, color="#666666")
    save(img, "fig4_4_executor.png")


if __name__ == "__main__":
    fig4_1(); fig4_2(); fig4_3(); fig4_4(); print("done")
