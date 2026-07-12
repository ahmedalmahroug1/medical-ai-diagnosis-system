# -*- coding: utf-8 -*-
"""
thesis/make_ch5_robot_figures.py
--------------------------------
Chapter-5 (The Robot Platform) figures, grounded in robot/: hardware architecture, the robot
consultation workflow, and the complete robot platform (physical components interfacing with the
software stack described in Chapter 3 — NOT a redraw of that architecture).
Run:  python thesis/make_ch5_robot_figures.py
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
        lines = _wrap(draw, text.replace("\n", " \n ").replace("\n", "\x00"), fnt, (w - 14) * S) \
            if "\n" not in text else text.split("\n")
        lines = text.split("\n") if "\n" in text else _wrap(draw, text, fnt, (w - 14) * S)
        asc, desc = fnt.getmetrics(); lh = asc + desc
        ty = cy * S - lh * len(lines) / 2
        for ln in lines:
            tw = draw.textlength(ln, font=fnt)
            draw.text((cx * S - tw / 2, ty), ln, font=fnt, fill=TEXT); ty += lh


def label(draw, x, y, text, size=12, color="#666666", bold=False, center=False):
    fnt = font(size, bold); tw = draw.textlength(text, font=fnt)
    draw.text(((x - (tw / S / 2 if center else 0)) * S, y * S), text, font=fnt, fill=color)


def arrow(draw, x0, y0, x1, y1, width=3, color=ARROW, head=9):
    draw.line([x0 * S, y0 * S, x1 * S, y1 * S], fill=color, width=width * S)
    ang = math.atan2((y1 - y0), (x1 - x0))
    for da in (math.radians(150), math.radians(-150)):
        draw.line([x1 * S, y1 * S, (x1 + head * math.cos(ang + da)) * S,
                   (y1 + head * math.sin(ang + da)) * S], fill=color, width=width * S)


def canvas(w, h):
    img = Image.new("RGB", (w * S, h * S), BG)
    return img, ImageDraw.Draw(img)


def save(img, name):
    img.save(os.path.join(OUT, name)); print("wrote", name, img.size)


# ── Figure 5-1: Hardware architecture ────────────────────────────────────────
def fig5_1():
    W, H = 760, 470
    img, d = canvas(W, H)
    cx = 400
    # peripherals
    box(d, 150, 55, 150, 46, "Camera", fill=GREY, edge=GREY_EDGE)
    box(d, 400, 55, 150, 46, "Microphone", fill=GREY, edge=GREY_EDGE)
    box(d, 650, 55, 150, 46, "Speaker", fill=GREY, edge=GREY_EDGE)
    # compute
    box(d, cx, 150, 470, 58, "Compute — Raspberry Pi 5 or development laptop\n(runs the software "
        "stack, see Chapter 3)", fill=ACCENT, edge=ACCENT_EDGE, fsize=14)
    arrow(d, 150, 78, 280, 124)              # camera -> compute (in)
    arrow(d, 400, 78, 400, 121)              # mic -> compute (in)
    arrow(d, 520, 124, 650, 78)              # compute -> speaker (out)
    # compute -> ESP32 -> PCA9685 -> servos
    box(d, cx, 260, 240, 50, "ESP32", fsize=16)
    arrow(d, cx, 179, cx, 235); label(d, cx + 12, 198, "USB Serial / WiFi", size=12)
    box(d, cx, 355, 240, 50, "PCA9685 driver", fsize=15)
    arrow(d, cx, 285, cx, 330); label(d, cx + 12, 300, "I2C", size=12)
    box(d, cx, 440, 300, 50, "Six servo motors", fill=SIDE, edge=SIDE_EDGE, fsize=15)
    arrow(d, cx, 380, cx, 415); label(d, cx + 12, 392, "PWM", size=12)
    save(img, "fig5r_1_hardware.png")


# ── Figure 5-2: Robot consultation workflow ──────────────────────────────────
def fig5_2():
    steps = [
        ("Patient", GREY, GREY_EDGE),
        ("Face recognition", BOX, BOX_EDGE),
        ("Concierge (conversation owner)", PURPLE, PURPLE_EDGE),
        ("Retrieval-Augmented CDSS", ACCENT, ACCENT_EDGE),
        ("Doctor approval", AMBER, AMBER_EDGE),
        ("Save visit (database)", GREY, GREY_EDGE),
        ("Speech output", BOX, BOX_EDGE),
        ("Robot motion", SIDE, SIDE_EDGE),
    ]
    W, H = 540, 70 * len(steps) + 30
    img, d = canvas(W, H)
    cx = W // 2; y = 45
    for i, (t, f, e) in enumerate(steps):
        box(d, cx, y, 360, 48, t, fill=f, edge=e, fsize=15)
        if i < len(steps) - 1:
            arrow(d, cx, y + 24, cx, y + 46)
        y += 70
    save(img, "fig5r_2_workflow.png")


# ── Figure 5-3: Complete robot platform (physical ↔ software, no redraw) ──────
def fig5_3():
    W, H = 820, 530
    img, d = canvas(W, H)
    # top row: input/output peripherals
    box(d, 160, 60, 160, 46, "Camera", fill=GREY, edge=GREY_EDGE)
    box(d, 410, 60, 160, 46, "Microphone", fill=GREY, edge=GREY_EDGE)
    box(d, 660, 60, 160, 46, "Speaker", fill=GREY, edge=GREY_EDGE)
    # central software block (referenced, not redrawn)
    box(d, 410, 210, 520, 80, "Software stack — Concierge + Retrieval-Augmented CDSS\n"
        "(see Chapter 3)", fill=PURPLE, edge=PURPLE_EDGE, fsize=14)
    arrow(d, 160, 83, 250, 168); label(d, 168, 116, "face image", size=11)
    arrow(d, 410, 83, 410, 168); label(d, 418, 116, "speech in", size=11)
    arrow(d, 590, 168, 660, 83); label(d, 600, 116, "speech out", size=11)
    # host annotation (right, clear of the motion arrow)
    box(d, 650, 330, 250, 50, "hosted on Raspberry Pi 5\nor development laptop", fill=ACCENT,
        edge=ACCENT_EDGE, fsize=12)
    arrow(d, 600, 305, 540, 252)             # host -> software (runs on)
    # motion chain (bottom)
    box(d, 160, 470, 160, 48, "ESP32", fsize=15)
    box(d, 410, 470, 180, 48, "PCA9685 driver", fsize=14)
    box(d, 670, 470, 180, 48, "Six servo motors", fill=SIDE, edge=SIDE_EDGE, fsize=14)
    arrow(d, 300, 252, 175, 444); label(d, 195, 350, "motion commands", size=11)
    arrow(d, 242, 470, 318, 470)
    arrow(d, 502, 470, 578, 470)
    save(img, "fig5r_3_platform.png")


if __name__ == "__main__":
    fig5_1(); fig5_2(); fig5_3(); print("done")
