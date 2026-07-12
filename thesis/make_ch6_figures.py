# -*- coding: utf-8 -*-
"""
thesis/make_ch6_figures.py
--------------------------
Chapter-7 (Conclusion) figure: the robot platform's implemented capabilities (vision, voice, and
motion, all integrated with the brain) and the on-device validation that remains as future work.
Run: python thesis/make_ch6_figures.py
"""
from __future__ import annotations
import math
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "figures")
os.makedirs(OUT, exist_ok=True)
S = 2
BG = "#FFFFFF"; TEXT = "#1A1A1A"; ARROW = "#5A5A5A"
GREEN = ("#E2EFDA", "#548235"); BLUE = ("#D6E4F0", "#2E6DA4")
PURPLE = ("#E6E0EC", "#7B5EA7"); ORANGE = ("#FCE4D6", "#C55A11")
GREY = ("#EDEDED", "#888888")
FONT = "C:/Windows/Fonts/arial.ttf"; FONTB = "C:/Windows/Fonts/arialbd.ttf"


def font(sz, bold=False):
    return ImageFont.truetype(FONTB if bold else FONT, sz * S)


def canvas(w, h):
    im = Image.new("RGB", (w * S, h * S), BG)
    return im, ImageDraw.Draw(im)


def arrow(d, x0, y0, x1, y1, w=3, color=ARROW, head=9):
    d.line([x0 * S, y0 * S, x1 * S, y1 * S], fill=color, width=w * S)
    ang = math.atan2(y1 - y0, x1 - x0)
    for da in (math.radians(150), math.radians(-150)):
        d.line([x1 * S, y1 * S, (x1 + head * math.cos(ang + da)) * S,
                (y1 + head * math.sin(ang + da)) * S], fill=color, width=w * S)


def stage(d, cx, cy, w, h, title, subs, col):
    x0, y0, x1, y1 = (cx - w / 2) * S, (cy - h / 2) * S, (cx + w / 2) * S, (cy + h / 2) * S
    d.rounded_rectangle([x0, y0, x1, y1], radius=12 * S, fill=col[0], outline=col[1], width=2 * S)
    tf = font(15, True); tw = d.textlength(title, font=tf)
    d.text((cx * S - tw / 2, y0 + 12 * S), title, font=tf, fill=col[1])
    sf = font(11)
    sy = y0 + 42 * S
    for ln in subs:
        lw = d.textlength(ln, font=sf)
        d.text((cx * S - lw / 2, sy), ln, font=sf, fill="#333333"); sy += 17 * S


def fig6_1():
    W, H = 920, 330
    im, d = canvas(W, H)
    tf = font(15, True)
    d.text((30 * S, 16 * S), "The robot platform: implemented capabilities and the validation "
           "ahead", font=tf, fill="#555555")
    cy, h, w = 120, 112, 200
    xs = [120, 340, 560, 790]
    stage(d, xs[0], cy, w, h, "Conversational brain", ["implemented", "Concierge + CDSS engine",
          "(Chapter 3)"], GREEN)
    stage(d, xs[1], cy, w, h, "Vision", ["implemented", "patient face recognition",
          "(Chapter 5)"], BLUE)
    stage(d, xs[2], cy, w, h, "Voice", ["implemented", "bilingual speech I/O",
          "(Chapter 5)"], PURPLE)
    stage(d, xs[3], cy, w, h, "Motion", ["implemented", "6 servos · ESP32 · PCA9685",
          "(Chapter 5)"], ORANGE)
    for a, b in zip(xs, xs[1:]):
        arrow(d, a + w / 2, cy, b - w / 2, cy)
    # downstream: future work
    fx, fy, fw, fh = 455, 270, 540, 60
    stage(d, fx, fy, fw, fh, "On-device validation & clinical study", ["future work"], GREY)
    arrow(d, 455, cy + h / 2, 455, fy - fh / 2)
    im.save(os.path.join(OUT, "fig6_1_roadmap.png"))
    print("wrote fig6_1_roadmap.png", im.size)


if __name__ == "__main__":
    fig6_1()
