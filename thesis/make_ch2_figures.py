# -*- coding: utf-8 -*-
"""
thesis/make_ch2_figures.py
--------------------------
Renders the five Chapter-2 figures as crisp PNG diagrams (Pillow), replacing the
plain text-arrow placeholders in the original draft. Run:  python thesis/make_ch2_figures.py
Output: thesis/figures/fig2_1..fig2_5.png  (rendered at 2x then kept high-res for Word).
"""
from __future__ import annotations
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "figures")
os.makedirs(OUT, exist_ok=True)

S = 2  # supersample factor for crisp text/edges

# palette
BG = "#FFFFFF"
BOX = "#D6E4F0"
BOX_EDGE = "#2E6DA4"
ACCENT = "#E2EFDA"
ACCENT_EDGE = "#548235"
SIDE = "#FCE4D6"
SIDE_EDGE = "#C55A11"
TEXT = "#1A1A1A"
ARROW = "#5A5A5A"

FONT_PATH = "C:/Windows/Fonts/arial.ttf"
FONT_BOLD = "C:/Windows/Fonts/arialbd.ttf"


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


def box(draw, cx, cy, w, h, text, fill=BOX, edge=BOX_EDGE, fsize=22, bold=False, radius=14):
    x0, y0 = (cx - w / 2) * S, (cy - h / 2) * S
    x1, y1 = (cx + w / 2) * S, (cy + h / 2) * S
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius * S, fill=fill, outline=edge, width=2 * S)
    fnt = font(fsize, bold)
    lines = _wrap(draw, text, fnt, (w - 16) * S)
    asc, desc = fnt.getmetrics()
    lh = asc + desc
    total = lh * len(lines)
    ty = cy * S - total / 2
    for ln in lines:
        tw = draw.textlength(ln, font=fnt)
        draw.text((cx * S - tw / 2, ty), ln, font=fnt, fill=TEXT)
        ty += lh


def arrow(draw, x0, y0, x1, y1, width=3, color=ARROW):
    import math
    draw.line([x0 * S, y0 * S, x1 * S, y1 * S], fill=color, width=width * S)
    ang = math.atan2((y1 - y0), (x1 - x0))
    a = 9
    for da in (math.radians(150), math.radians(-150)):
        hx = x1 + a * math.cos(ang + da)
        hy = y1 + a * math.sin(ang + da)
        draw.line([x1 * S, y1 * S, hx * S, hy * S], fill=color, width=width * S)


def caption(draw, W, y, text):
    # Captions are added as real text in the .docx (for the List of Figures), not baked
    # into the image. Kept as a no-op so callers stay unchanged.
    return


def canvas(w, h):
    img = Image.new("RGB", (w * S, h * S), BG)
    return img, ImageDraw.Draw(img)


def save(img, name):
    # keep high-res; Word will scale to display size
    img.save(os.path.join(OUT, name))
    print("wrote", name, img.size)


# ── Figure 2.1: Evolution of LLM customization techniques ────────────────────
def fig2_1():
    W, H = 520, 318
    img, d = canvas(W, H)
    cx = 260
    box(d, cx, 60, 300, 56, "Prompt Engineering", fsize=22, bold=True)
    arrow(d, cx, 90, cx, 128)
    box(d, cx, 160, 300, 56, "Fine-Tuning", fsize=22, bold=True)
    arrow(d, cx, 190, cx, 228)
    box(d, cx, 270, 360, 64, "Retrieval-Augmented Generation (RAG)",
        fill=ACCENT, edge=ACCENT_EDGE, fsize=21, bold=True)
    # side label
    fnt = font(16)
    d.text((430 * S, 150 * S), "increasing\naccess to\nexternal\nknowledge", font=fnt, fill="#888888")
    caption(d, W, 332, "Figure 2.1  Evolution of LLM customization techniques")
    save(img, "fig2_1_customization.png")


# ── Figure 2.2: General architecture of RAG ──────────────────────────────────
def fig2_2():
    W, H = 600, 420
    img, d = canvas(W, H)
    cx = 360
    box(d, cx, 45, 240, 50, "User Query", fsize=21, bold=True)
    arrow(d, cx, 70, cx, 102)
    box(d, cx, 130, 240, 50, "Retriever", fsize=21, bold=True)
    # knowledge base feeds retriever
    box(d, 130, 130, 180, 60, "Knowledge Base\n(medical literature,\nguidelines)",
        fill=SIDE, edge=SIDE_EDGE, fsize=16)
    arrow(d, 222, 130, 238, 130)
    arrow(d, cx, 155, cx, 187)
    box(d, cx, 215, 240, 50, "Retrieved Documents", fsize=19, bold=True)
    arrow(d, cx, 240, cx, 272)
    box(d, cx, 300, 240, 50, "Large Language Model", fsize=19, bold=True)
    arrow(d, cx, 325, cx, 357)
    box(d, cx, 385, 240, 50, "Generated Response",
        fill=ACCENT, edge=ACCENT_EDGE, fsize=20, bold=True)
    caption(d, W, 412, "Figure 2.2  General architecture of Retrieval-Augmented Generation")
    save(img, "fig2_2_rag_arch.png")


# ── Figure 2.3: Evolution of medical RAG systems ─────────────────────────────
def fig2_3():
    W, H = 560, 425
    img, d = canvas(W, H)
    cx = 280
    items = [
        ("Traditional RAG", BOX, BOX_EDGE),
        ("RAG-Fusion  (improved retrieval)", BOX, BOX_EDGE),
        ("MetaRAG  (retrieval + meta-reasoning)", BOX, BOX_EDGE),
        ("Self-RAG  (retrieval + self-reflection)", BOX, BOX_EDGE),
        ("i-MedRAG  (iterative retrieval + medical reasoning)", ACCENT, ACCENT_EDGE),
    ]
    y = 45
    for i, (t, f, e) in enumerate(items):
        box(d, cx, y, 440, 52, t, fill=f, edge=e, fsize=19, bold=True)
        if i < len(items) - 1:
            arrow(d, cx, y + 26, cx, y + 56)
        y += 86
    caption(d, W, 446, "Figure 2.3  Evolution of medical RAG systems")
    save(img, "fig2_3_medical_rag.png")


# ── Figure 2.4: Conversational diagnostic loop ───────────────────────────────
def fig2_4():
    W, H = 620, 412
    img, d = canvas(W, H)
    cx = 250
    seq = ["Patient Symptoms", "Hypothesis Generation", "Question Selection",
           "Patient Response", "Hypothesis Update"]
    y = 45
    ys = []
    for i, t in enumerate(seq):
        f, e = (ACCENT, ACCENT_EDGE) if i == 0 else (BOX, BOX_EDGE)
        box(d, cx, y, 250, 50, t, fill=f, edge=e, fsize=19, bold=True)
        ys.append(y)
        if i < len(seq) - 1:
            arrow(d, cx, y + 25, cx, y + 55)
        y += 80
    # feedback arrow: Hypothesis Update -> Question Selection (loop on the right)
    rx = cx + 125
    qy, uy = ys[2], ys[4]
    d.line([rx * S, uy * S, (rx + 110) * S, uy * S], fill="#C55A11", width=3 * S)
    d.line([(rx + 110) * S, uy * S, (rx + 110) * S, qy * S], fill="#C55A11", width=3 * S)
    arrow(d, rx + 110, qy, rx, qy, color="#C55A11")
    fnt = font(15, bold=True)
    d.text(((rx + 118) * S, ((qy + uy) / 2 - 8) * S), "iterate", font=fnt, fill="#C55A11")
    caption(d, W, 446, "Figure 2.4  Conversational diagnostic process (iterative loop)")
    save(img, "fig2_4_conversational.png")


# ── Figure 2.5: Single-agent vs multi-agent ──────────────────────────────────
def fig2_5():
    W, H = 720, 326
    img, d = canvas(W, H)
    lx, rx = 185, 535
    # headers
    box(d, lx, 45, 280, 48, "Single-Agent System", fill="#EDEDED", edge="#888888", fsize=20, bold=True)
    box(d, rx, 45, 280, 48, "Multi-Agent System", fill="#EDEDED", edge="#888888", fsize=20, bold=True)
    # left column
    box(d, lx, 130, 260, 50, "Single Reasoning Process", fsize=18, bold=True)
    arrow(d, lx, 155, lx, 192)
    box(d, lx, 220, 260, 50, "Final Response", fill=ACCENT, edge=ACCENT_EDGE, fsize=18, bold=True)
    # right column
    box(d, rx, 125, 280, 48, "Specialized Agents", fsize=17, bold=True)
    arrow(d, rx, 149, rx, 178)
    box(d, rx, 205, 280, 52, "Collaboration &\nInformation Exchange", fsize=16, bold=True)
    arrow(d, rx, 231, rx, 262)
    box(d, rx, 290, 280, 48, "Integrated Decision", fill=ACCENT, edge=ACCENT_EDGE, fsize=18, bold=True)
    # divider
    d.line([360 * S, 80 * S, 360 * S, 320 * S], fill="#CCCCCC", width=2 * S)
    caption(d, W, 336, "Figure 2.5  Single-agent versus multi-agent architectures")
    save(img, "fig2_5_agents.png")


if __name__ == "__main__":
    fig2_1(); fig2_2(); fig2_3(); fig2_4(); fig2_5()
    print("All figures written to", OUT)
