# -*- coding: utf-8 -*-
"""
thesis/make_ch1_figures.py
--------------------------
Chapter-1 (Introduction) figure: a single high-level overview of the whole system — the patient,
the robot embodiment, the Concierge that owns the conversation, the retrieval-augmented CDSS
engine it consults, and the asynchronous doctor-approval and persistence tail. It is a map for
the reader, deliberately above the detail of Chapters 3-5. Grounded in app/ and robot/.
Run: python thesis/make_ch1_figures.py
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
AMBER = "#FFF2CC"; AMBER_EDGE = "#BF9000"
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


def box(draw, cx, cy, w, h, text, fill=BOX, edge=BOX_EDGE, fsize=15, bold=True, radius=12):
    x0, y0 = (cx - w / 2) * S, (cy - h / 2) * S
    x1, y1 = (cx + w / 2) * S, (cy + h / 2) * S
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius * S, fill=fill, outline=edge,
                           width=2 * S)
    if text:
        fnt = font(fsize, bold)
        lines = text.split("\n") if "\n" in text else _wrap(draw, text, fnt, (w - 14) * S)
        asc, desc = fnt.getmetrics(); lh = asc + desc
        ty = cy * S - lh * len(lines) / 2
        for ln in lines:
            tw = draw.textlength(ln, font=fnt)
            draw.text((cx * S - tw / 2, ty), ln, font=fnt, fill=TEXT); ty += lh


def label(draw, x, y, text, size=11, color="#666666", bold=False, center=False):
    fnt = font(size, bold); tw = draw.textlength(text, font=fnt)
    draw.text(((x - (tw / S / 2 if center else 0)) * S, y * S), text, font=fnt, fill=color)


def arrow(draw, x0, y0, x1, y1, width=3, color=ARROW, head=9, two=False):
    draw.line([x0 * S, y0 * S, x1 * S, y1 * S], fill=color, width=width * S)
    for (ax, ay, bx, by) in ([(x0, y0, x1, y1)] + ([(x1, y1, x0, y0)] if two else [])):
        ang = math.atan2((by - ay), (bx - ax))
        for da in (math.radians(150), math.radians(-150)):
            draw.line([bx * S, by * S, (bx + head * math.cos(ang + da)) * S,
                       (by + head * math.sin(ang + da)) * S], fill=color, width=width * S)


def canvas(w, h):
    img = Image.new("RGB", (w * S, h * S), BG)
    return img, ImageDraw.Draw(img)


def save(img, name):
    img.save(os.path.join(OUT, name)); print("wrote", name, img.size)


# ── Figure 1-1: system overview ──────────────────────────────────────────────
def fig1_1():
    W, H = 900, 500
    img, d = canvas(W, H)
    # top band: patient -> robot embodiment -> concierge
    box(d, 110, 70, 150, 56, "Patient", fill=GREY, edge=GREY_EDGE)
    box(d, 380, 70, 250, 56, "Robot embodiment\ncamera · microphone · speaker · 6 servos",
        fill=SIDE, edge=SIDE_EDGE, fsize=13)
    box(d, 700, 70, 220, 56, "Concierge\n(owns the bilingual conversation)",
        fill=PURPLE, edge=PURPLE_EDGE, fsize=13)
    arrow(d, 110, 98, 110, 200); label(d, 120, 130, "sees, speaks, hears", size=11)
    arrow(d, 186, 70, 254, 70, two=True)          # patient <-> robot
    arrow(d, 506, 70, 589, 70)                     # robot -> concierge
    # middle: CDSS engine with three peer paths + RAG (title above the inner boxes)
    box(d, 700, 214, 360, 84, "", fill=ACCENT, edge=ACCENT_EDGE)
    label(d, 700, 182, "CDSS reasoning engine — Retrieval-Augmented", size=12, color=ACCENT_EDGE,
          bold=True, center=True)
    box(d, 590, 224, 110, 40, "Diagnosis\n+ milestone", fill="#FFFFFF", edge=ACCENT_EDGE, fsize=11)
    box(d, 700, 224, 100, 40, "Treatment", fill="#FFFFFF", edge=ACCENT_EDGE, fsize=11)
    box(d, 810, 224, 110, 40, "Laboratory\nreview", fill="#FFFFFF", edge=ACCENT_EDGE, fsize=11)
    arrow(d, 700, 98, 700, 171, two=True); label(d, 712, 126, "consults / results", size=11)
    # knowledge source feeding RAG
    box(d, 200, 224, 200, 50, "Medical knowledge\n(retrieved evidence)", fill=BOX, edge=BOX_EDGE,
        fsize=12)
    arrow(d, 300, 224, 519, 224); label(d, 330, 202, "retrieval", size=11)
    # bottom band: working diagnosis -> doctor approval -> saved visit
    box(d, 230, 370, 250, 60, "Working diagnosis + report\n(saved pending approval)",
        fill=BOX, edge=BOX_EDGE, fsize=12)
    box(d, 520, 370, 200, 60, "Doctor approval\n(asynchronous)", fill=AMBER, edge=AMBER_EDGE,
        fsize=13)
    box(d, 780, 370, 190, 60, "Saved visit\n(SQLite database)", fill=GREY, edge=GREY_EDGE,
        fsize=13)
    arrow(d, 660, 256, 315, 340); label(d, 452, 280, "working diagnosis", size=11)
    arrow(d, 355, 370, 419, 370)
    arrow(d, 620, 370, 684, 370)
    # footer note
    label(d, W / 2, 452, "Bilingual (Arabic / English) · decision support that defers final "
          "authority to a licensed clinician", size=11, color="#777777", center=True)
    save(img, "fig1_1_overview.png")


if __name__ == "__main__":
    fig1_1(); print("done")
