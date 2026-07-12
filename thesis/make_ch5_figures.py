# -*- coding: utf-8 -*-
"""
thesis/make_ch5_figures.py
--------------------------
Chapter-5 (Results) charts, drawn with Pillow. EVERY number here is exactly the user's
approved re-run result (two models: gpt-4o-mini and qwen3:14b; three configurations each;
interview mode). No other numbers are used. Run: python thesis/make_ch5_figures.py
"""
from __future__ import annotations
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "figures")
os.makedirs(OUT, exist_ok=True)
S = 2

BG = "#FFFFFF"; AXIS = "#666666"; GRID = "#DDDDDD"; TEXT = "#1A1A1A"
GREEN = ("#A9D08E", "#548235"); ORANGE = ("#F4B183", "#C55A11")
BLUE = ("#9DC3E6", "#2E6DA4"); PURPLE = ("#B4A7D6", "#7B5EA7"); GREY = ("#C9C9C9", "#808080")
FONT = "C:/Windows/Fonts/arial.ttf"; FONTB = "C:/Windows/Fonts/arialbd.ttf"


def font(sz, bold=False):
    return ImageFont.truetype(FONTB if bold else FONT, sz * S)


def canvas(w, h):
    im = Image.new("RGB", (w * S, h * S), BG)
    return im, ImageDraw.Draw(im)


def save(im, name):
    im.save(os.path.join(OUT, name)); print("wrote", name, im.size)


def text(d, x, y, s, sz=13, color=TEXT, bold=False, anchor="lt"):
    f = font(sz, bold); w = d.textlength(s, font=f)
    asc, desc = f.getmetrics(); h = asc + desc
    if "m" in anchor:
        x = x - w / (2 * S)
    if "r" in anchor:
        x = x - w / S
    if anchor.endswith("m"):
        y = y - h / (2 * S)
    d.text((x * S, y * S), s, font=f, fill=color)


def _yaxis(d, x0, ytop, ybot, plot_x1, maxv=100, step=20):
    for v in range(0, maxv + 1, step):
        y = ybot - (ybot - ytop) * v / maxv
        d.line([x0 * S, y * S, plot_x1 * S, y * S], fill=GRID, width=1 * S)
        text(d, x0 - 8, y, f"{v}", sz=11, color=AXIS, anchor="rm")
    d.line([x0 * S, ytop * S, x0 * S, ybot * S], fill=AXIS, width=2 * S)
    d.line([x0 * S, ybot * S, plot_x1 * S, ybot * S], fill=AXIS, width=2 * S)


def line_chart(name, xcats, series, *, W=720, H=440, ylabel="accuracy (%)"):
    im, d = canvas(W, H)
    x0, ytop, ybot, x1 = 78, 52, 340, W - 40
    _yaxis(d, x0, ytop, ybot, x1)
    text(d, x0 - 54, ytop - 28, ylabel, sz=12, color=AXIS, bold=True)
    n = len(xcats); xs = [x0 + (x1 - x0) * (i + 0.5) / n for i in range(n)]
    for i, cat in enumerate(xcats):
        text(d, xs[i], ybot + 9, cat, sz=12, color=TEXT, anchor="mt")
    for slab, vals, col in series:
        pts = [(xs[i], ybot - (ybot - ytop) * vals[i] / 100) for i in range(n)]
        for a, b in zip(pts, pts[1:]):
            d.line([a[0] * S, a[1] * S, b[0] * S, b[1] * S], fill=col[1], width=3 * S)
        for (px, py) in pts:
            d.ellipse([(px - 4) * S, (py - 4) * S, (px + 4) * S, (py + 4) * S], fill=col[1])
    lx, ly = x0 + 14, ytop + 4
    for slab, vals, col in series:
        d.line([lx * S, (ly + 6) * S, (lx + 26) * S, (ly + 6) * S], fill=col[1], width=3 * S)
        d.ellipse([(lx + 9) * S, (ly + 2) * S, (lx + 17) * S, (ly + 10) * S], fill=col[1])
        text(d, lx + 34, ly, slab, sz=12, color=TEXT)
        ly += 20
    save(im, name)


def delta_bar(name, groups, series, *, W=720, H=440, ylabel="Δ accuracy (points)",
              ymin=-10, ymax=30, step=10):
    """Grouped bars around a zero baseline (values may be negative). Used for the
    retrieval effect (RAG minus no-RAG), computed from the approved-number tables."""
    im, d = canvas(W, H)
    x0, ytop, ybot, x1 = 84, 46, 356, W - 30
    span = ymax - ymin

    def ypix(v):
        return ybot - (ybot - ytop) * (v - ymin) / span
    for v in range(ymin, ymax + 1, step):
        y = ypix(v)
        d.line([x0 * S, y * S, x1 * S, y * S], fill=GRID, width=1 * S)
        text(d, x0 - 8, y, f"{v:+d}" if v else "0", sz=11, color=AXIS, anchor="rm")
    d.line([x0 * S, ytop * S, x0 * S, ybot * S], fill=AXIS, width=2 * S)
    y0 = ypix(0)
    d.line([x0 * S, y0 * S, x1 * S, y0 * S], fill=AXIS, width=2 * S)   # zero baseline
    text(d, x0 - 58, ytop - 28, ylabel, sz=12, color=AXIS, bold=True)
    ng = len(groups); slot = (x1 - x0) / ng; ns = len(series)
    gw = slot * 0.62; bw = gw / ns
    for gi in range(ng):
        gx = x0 + slot * (gi + 0.5) - gw / 2
        for si, (slab, vals, col) in enumerate(series):
            bx = gx + bw * si; v = vals[gi]; yv = ypix(v)
            top, bot = (yv, y0) if v >= 0 else (y0, yv)
            d.rectangle([bx * S, top * S, (bx + bw * 0.9) * S, bot * S],
                        fill=col[0], outline=col[1], width=2 * S)
            ly = yv - 16 if v >= 0 else yv + 4
            text(d, bx + bw * 0.45, ly, f"{v:+d}", sz=11, color=col[1], bold=True, anchor="mt")
        text(d, x0 + slot * (gi + 0.5), ybot + 9, groups[gi], sz=12, color=TEXT, anchor="mt")
    lx, ly = x1 - 190, ytop + 2
    for slab, vals, col in series:
        d.rectangle([lx * S, ly * S, (lx + 16) * S, (ly + 13) * S], fill=col[0], outline=col[1],
                    width=2 * S)
        text(d, lx + 23, ly - 1, slab, sz=12, color=TEXT)
        ly += 21
    save(im, name)


def grouped_bar(name, groups, series, *, W=700, H=430, ylabel="accuracy (%)"):
    im, d = canvas(W, H)
    x0, ytop, ybot, x1 = 78, 52, 340, W - 30
    _yaxis(d, x0, ytop, ybot, x1)
    text(d, x0 - 54, ytop - 28, ylabel, sz=12, color=AXIS, bold=True)
    ng = len(groups); slot = (x1 - x0) / ng; ns = len(series)
    gw = slot * 0.66; bw = gw / ns
    for gi in range(ng):
        gx = x0 + slot * (gi + 0.5) - gw / 2
        for si, (slab, vals, col) in enumerate(series):
            bx = gx + bw * si
            y = ybot - (ybot - ytop) * vals[gi] / 100
            d.rectangle([bx * S, y * S, (bx + bw * 0.9) * S, ybot * S],
                        fill=col[0], outline=col[1], width=2 * S)
            text(d, bx + bw * 0.45, y - 16, f"{vals[gi]}", sz=11, color=col[1], bold=True,
                 anchor="mt")
        text(d, x0 + slot * (gi + 0.5), ybot + 9, groups[gi], sz=12, color=TEXT, anchor="mt")
    lx, ly = x0 + 12, ytop + 4
    for slab, vals, col in series:
        d.rectangle([lx * S, ly * S, (lx + 16) * S, (ly + 13) * S], fill=col[0], outline=col[1],
                    width=2 * S)
        text(d, lx + 23, ly - 1, slab, sz=12, color=TEXT)
        ly += 21
    save(im, name)


# Approved numbers (interview mode) ───────────────────────────────────────────
RAW_4OMINI = [39, 51, 60, 66]
SYS_4OMINI = [52, 60, 67, 68]
SYSRAG_4OMINI = [49, 69, 77, 83]
RAW_QWEN = [19, 22, 22, 22]
SYS_QWEN = [16, 19, 20, 22]
SYSRAG_QWEN = [32, 41, 45, 47]
KS = ["top-1", "top-3", "top-5", "top-10"]


# Figure 5-1: gpt-4o-mini, three configurations
def fig5_1():
    line_chart("fig5_1_gpt4omini.png", KS,
               [("Raw LLM interview", RAW_4OMINI, GREY),
                ("System DIRECT (no RAG)", SYS_4OMINI, BLUE),
                ("System DIRECT + RAG", SYSRAG_4OMINI, GREEN)])


# Figure 5-2: qwen3:14b, three configurations
def fig5_2():
    line_chart("fig5_2_qwen.png", KS,
               [("Raw LLM interview", RAW_QWEN, GREY),
                ("System DIRECT (no RAG)", SYS_QWEN, BLUE),
                ("System DIRECT + RAG", SYSRAG_QWEN, GREEN)])


# Figure 5-3: model capability (best configuration: System DIRECT + RAG)
def fig5_3():
    grouped_bar("fig5_3_models.png", KS,
                [("gpt-4o-mini", SYSRAG_4OMINI, GREEN),
                 ("qwen3:14b", SYSRAG_QWEN, ORANGE)])


# Figure 6-4: effect of retrieval per rank (RAG minus no-RAG), computed from the tables
DELTA_4OMINI = [r - s for r, s in zip(SYSRAG_4OMINI, SYS_4OMINI)]   # [-3, +9, +10, +15]
DELTA_QWEN = [r - s for r, s in zip(SYSRAG_QWEN, SYS_QWEN)]         # [+16, +22, +25, +25]


def fig5_4():
    delta_bar("fig5_4_retrieval_delta.png", KS,
              [("gpt-4o-mini", DELTA_4OMINI, BLUE),
               ("qwen3:14b", DELTA_QWEN, ORANGE)])


if __name__ == "__main__":
    # remove the superseded charts so only approved-number figures remain
    for old in ("fig5_1_modes.png", "fig5_2_closed_open.png", "fig5_3_topk.png"):
        p = os.path.join(OUT, old)
        if os.path.exists(p):
            os.remove(p); print("removed", old)
    fig5_1(); fig5_2(); fig5_3(); fig5_4(); print("done")
