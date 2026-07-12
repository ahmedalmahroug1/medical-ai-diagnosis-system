# -*- coding: utf-8 -*-
"""
thesis/make_photo_placeholders.py
---------------------------------
Creates thesis/photos/ and, for any photo that is still MISSING, writes a labelled
placeholder PNG so the thesis build succeeds before the real photographs exist. It NEVER
overwrites a file that is already there, so once Ahmed drops a real photo in with the same
filename, re-running this script leaves it untouched and the next thesis build picks it up.

This file doubles as the SHOT LIST: each entry below is the photograph to take, the
filename to save it under, and the orientation to shoot. Run: python thesis/make_photo_placeholders.py
"""
from __future__ import annotations
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
PHOTOS = os.path.join(HERE, "photos")
os.makedirs(PHOTOS, exist_ok=True)

FONT = "C:/Windows/Fonts/arial.ttf"
FONTB = "C:/Windows/Fonts/arialbd.ttf"

# filename, Figure number, orientation (w, h), what to shoot
SHOTS = [
    ("photo_1_full_robot.png", "5-4", (900, 1200),
     "Full robot, front view. The whole assembled platform in frame, upright, on a plain "
     "uncluttered background with even lighting."),
    ("photo_2_head_face.png", "5-5", (900, 1200),
     "The head close-up. Show the animated face on the screen and the camera used for patient "
     "recognition; fill the frame with the head."),
    ("photo_3_neck_servos.png", "5-6", (1200, 800),
     "The motion mechanism. The servo-driven neck/joints that move the robot — get close enough "
     "to see the servo horns and linkages."),
    ("photo_4_electronics.png", "5-7", (1200, 800),
     "The control electronics. The ESP32 board and the PCA9685 driver with the servo wiring; a "
     "clear top-down shot of the boards."),
    ("photo_5_compute.png", "5-8", (1200, 800),
     "The compute tier and peripherals. The Raspberry Pi 5 (or the development laptop) together "
     "with the camera, microphone, and speaker."),
    ("photo_6_consultation.png", "5-9", (1200, 800),
     "The robot in a consultation. The robot facing a person mid-conversation, to show it working "
     "in use (staged is fine)."),
]


def font(sz, bold=False):
    return ImageFont.truetype(FONTB if bold else FONT, sz)


def wrap(draw, text, fnt, max_w):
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


def placeholder(path, fignum, size, desc):
    w, h = size
    im = Image.new("RGB", (w, h), "#EEEEEE")
    d = ImageDraw.Draw(im)
    # dashed border
    m, dash = 24, 18
    for x in range(m, w - m, dash * 2):
        d.line([x, m, min(x + dash, w - m), m], fill="#B0B0B0", width=3)
        d.line([x, h - m, min(x + dash, w - m), h - m], fill="#B0B0B0", width=3)
    for y in range(m, h - m, dash * 2):
        d.line([m, y, m, min(y + dash, h - m)], fill="#B0B0B0", width=3)
        d.line([w - m, y, w - m, min(y + dash, h - m)], fill="#B0B0B0", width=3)
    # simple camera glyph
    cx, cy = w // 2, int(h * 0.30)
    bw, bh = 150, 100
    d.rounded_rectangle([cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2],
                        radius=14, outline="#8A8A8A", width=5)
    d.rectangle([cx - 26, cy - bh // 2 - 16, cx + 26, cy - bh // 2], fill="#8A8A8A")
    d.ellipse([cx - 34, cy - 34, cx + 34, cy + 34], outline="#8A8A8A", width=5)
    # labels
    d.text((cx, cy + 92), "PHOTO PLACEHOLDER", font=font(30, True), fill="#666666", anchor="mm")
    d.text((cx, cy + 132), f"Figure {fignum}", font=font(24, True), fill="#888888", anchor="mm")
    d.text((cx, cy + 168), os.path.basename(path), font=font(20), fill="#999999", anchor="mm")
    fnt = font(22)
    lines = wrap(d, desc, fnt, w - 120)
    ty = int(h * 0.60)
    for ln in lines:
        d.text((cx, ty), ln, font=fnt, fill="#555555", anchor="mm"); ty += 32
    d.text((cx, h - 60), "Replace this file with the real photo (keep the same filename).",
           font=font(18, True), fill="#777777", anchor="mm")
    im.save(path)


if __name__ == "__main__":
    print("Photo folder:", PHOTOS)
    print("\nSHOT LIST — take these six photographs and save each into thesis/photos/")
    print("with the exact filename shown (any resolution; the orientation is a suggestion):\n")
    made = kept = 0
    for name, fignum, size, desc in SHOTS:
        path = os.path.join(PHOTOS, name)
        exists = os.path.exists(path)
        orient = "portrait" if size[1] > size[0] else "landscape"
        print(f"  Figure {fignum}  {name:26s} [{orient}]")
        print(f"      {desc}")
        if exists:
            kept += 1
            print("      -> real/existing file kept.\n")
        else:
            placeholder(path, fignum, size, desc)
            made += 1
            print("      -> placeholder written.\n")
    print(f"done: {made} placeholder(s) written, {kept} existing file(s) kept.")
