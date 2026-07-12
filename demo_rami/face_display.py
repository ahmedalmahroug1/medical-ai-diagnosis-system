"""
demo_rami/face_display.py
-------------------------
طبقة عرض إطار الوجه 16×16 (التي ينتجها face.py) على وسيط ما. الفصل متعمَّد: نفس
الإطار يظهر إمّا على نافذة على اللابتوب (للتجربة بلا عتاد) أو على شاشات MAX7219
الحقيقية عبر ESP32 — بلا أي فرق في الرسوم.

المصارف (sinks):
  - PygameFaceSink  : نافذة على شاشة الحاسوب، LEDات مستديرة بوهج + فواصل بين اللوحات.
  - ConsoleFaceSink : بديل نصّي (ANSI) لو تعذّر pygame.
  - Esp32FaceSink   : الشاشات الحقيقية — يحوّل الإطار إلى بايتات الأجهزة (حسب هندسة
                      config.FACE_PANELS) ويرسل "F <hex>" عبر MotorController.
  - FanoutFaceSink  : يمرّر الإطار لعدّة مصارف (محاكي + عتاد معاً).
  - NullFaceSink    : لا شيء.

هندسة الوجه كلّها في config.FACE_PANELS (ترتيب السلسلة + الدوران + الانعكاس) — لا
شيء مبثوث في الكود، فتُعايَر دون إعادة فلاش الفيرموير.
"""
from __future__ import annotations

from typing import Protocol

import numpy as np

from demo_rami import config as cfg


# ─────────────────────────────────────────────────────────────────────────────
# هندسة: إطار منطقي 16×16 → 32 بايت (4 أجهزة × 8 صفوف) بترتيب السلسلة
# ─────────────────────────────────────────────────────────────────────────────

def frame_to_device_bytes(frame: np.ndarray) -> list[int]:
    """يحوّل الإطار المنطقي 16×16 إلى 32 بايت (4 أجهزة × 8 صفوف) بترتيب السلسلة.
    طبقتان مستقلّتان من التحويل:
      1) دوران/انعكاس التركيب لكل لوحة (FACE_PANELS.rotate/mirror) — يعوّض كيف
         رُكّبت اللوحة فيزيائياً في الوجه.
      2) اصطلاح الوحدة الداخلي (FACE_TRANSPOSE/BIT_REVERSE/ROW_REVERSE) — يعوّض
         كيف وصّل الطراز نفسه صفوفه/أعمدته/بتّاته، ومطابق لكل اللوحات، فيُطبَّق بعد
         دوران التركيب. يحدّده الموالِف --tune."""
    transpose = getattr(cfg, "FACE_TRANSPOSE", False)
    bit_reverse = getattr(cfg, "FACE_BIT_REVERSE", False)
    row_reverse = getattr(cfg, "FACE_ROW_REVERSE", False)
    out: list[int] = []
    for panel in cfg.FACE_PANELS:
        x, y = panel["x"], panel["y"]
        block = frame[y:y + 8, x:x + 8]
        # (1) تحويل التركيب لكل لوحة
        k = (int(panel.get("rotate", 0)) // 90) % 4
        if k:
            block = np.rot90(block, k)              # تدوير عكس عقارب الساعة
        if panel.get("mirror", False):
            block = block[:, ::-1]
        # (2) اصطلاح الوحدة الداخلي (عام لكل اللوحات، بعد التركيب)
        if transpose:
            block = block.T                         # الوحدة موصّلة «عمود = رقم»
        rows = range(7, -1, -1) if row_reverse else range(8)
        for r in rows:
            byte = 0
            for c in range(8):
                if block[r, c]:
                    byte |= (1 << ((7 - c) if bit_reverse else c))
            out.append(byte)
    return out


def device_bytes_to_hex(device_bytes: list[int]) -> str:
    return "".join(f"{b & 0xFF:02x}" for b in device_bytes)


# ─────────────────────────────────────────────────────────────────────────────
# الواجهة
# ─────────────────────────────────────────────────────────────────────────────

class FaceSink(Protocol):
    def show(self, frame: np.ndarray) -> None: ...
    def blank(self) -> None: ...
    def close(self) -> None: ...


class NullFaceSink:
    def show(self, frame: np.ndarray) -> None: ...
    def blank(self) -> None: ...
    def close(self) -> None: ...


class FanoutFaceSink:
    """يمرّر كل إطار لعدّة مصارف (مثلاً: المحاكي + العتاد الحقيقي في آنٍ واحد)."""

    def __init__(self, *sinks: FaceSink) -> None:
        self._sinks = [s for s in sinks if s is not None]

    def show(self, frame: np.ndarray) -> None:
        for s in self._sinks:
            s.show(frame)

    def blank(self) -> None:
        for s in self._sinks:
            s.blank()

    def close(self) -> None:
        for s in self._sinks:
            s.close()


# ─────────────────────────────────────────────────────────────────────────────
# العتاد الحقيقي: ESP32 → MAX7219
# ─────────────────────────────────────────────────────────────────────────────

class Esp32FaceSink:
    """يرسل الإطار إلى الشاشات عبر MotorController (نفس اتصال ESP32 والسيرفوات).
    يرسل فقط الإطار الذي تغيّر (يوفّر ازدحام الاتصال أثناء الثبات بين الرمشات)."""

    def __init__(self, motor, brightness: int | None = None) -> None:
        self._motor = motor
        self._last_hex: str | None = None
        try:
            b = cfg.FACE_BRIGHTNESS if brightness is None else brightness
            self._motor.raw(f"B {max(0, min(15, int(b)))}")
        except Exception as exc:  # noqa: BLE001 - غياب العتاد لا يوقف العرض
            print(f"[face] تعذّر ضبط السطوع: {exc}")

    def show(self, frame: np.ndarray) -> None:
        hexstr = device_bytes_to_hex(frame_to_device_bytes(frame))
        if hexstr == self._last_hex:
            return
        self._last_hex = hexstr
        try:
            self._motor.raw(f"F {hexstr}")
        except Exception as exc:  # noqa: BLE001
            print(f"[face] فشل إرسال إطار الوجه: {exc}")

    def blank(self) -> None:
        self.show(np.zeros((cfg.FACE_H, cfg.FACE_W), dtype=np.uint8))

    def close(self) -> None:
        self.blank()

    # ── معايرة: إضاءة جهاز واحد في السلسلة (يتجاوز الهندسة تماماً) ────────────
    def light_chain_device(self, index: int) -> None:
        """أضئ الجهاز رقم index في السلسلة بالكامل والباقي مطفأ — لمعرفة أي لوحة
        فيزيائية هي device 0/1/2/3 (الخطوة الأولى في المعايرة)."""
        device_bytes = [0] * 32
        for r in range(8):
            device_bytes[index * 8 + r] = 0xFF
        self._last_hex = None
        try:
            self._motor.raw(f"F {device_bytes_to_hex(device_bytes)}")
        except Exception as exc:  # noqa: BLE001
            print(f"[face] فشل إضاءة الجهاز {index}: {exc}")

    def set_brightness(self, b: int) -> None:
        try:
            self._motor.raw(f"B {max(0, min(15, int(b)))}")
        except Exception as exc:  # noqa: BLE001
            print(f"[face] تعذّر ضبط السطوع: {exc}")


# ─────────────────────────────────────────────────────────────────────────────
# المحاكي: نافذة pygame على اللابتوب (تحاكي شكل الشاشات الحقيقية)
# ─────────────────────────────────────────────────────────────────────────────

class PygameFaceSink:
    """نافذة تعرض الوجه 16×16 بـLEDات مستديرة حمراء ووهج وفواصل بين اللوحات الأربع
    — كي تُشبه الشاشات الحقيقية وتجرّب كل التعابير فوراً بلا عتاد."""

    ON = (255, 60, 40)
    ON_GLOW = (120, 20, 12)
    OFF = (34, 16, 16)
    BG = (12, 12, 16)
    SEAM = (40, 40, 48)

    def __init__(self, scale: int = 26, gap: int = 12, title: str = "Dr. Rami — Face") -> None:
        import pygame
        self._pg = pygame
        pygame.init()
        pygame.display.set_caption(title)
        self.scale = scale
        self.gap = gap                              # فاصل بين نصفَي 8×8 (يحاكي حافة اللوحات)
        self.pad = scale                            # هامش حول الوجه
        side = cfg.FACE_W * scale + gap + 2 * self.pad
        self._extra = 46                            # شريط سفلي لاسم التعبير
        self._screen = pygame.display.set_mode((side, side + self._extra))
        self._font = pygame.font.SysFont("consolas", 20)
        self._label = ""

    def _pos(self, r: int, c: int) -> tuple[int, int]:
        gx = self.gap if c >= cfg.FACE_W // 2 else 0
        gy = self.gap if r >= cfg.FACE_H // 2 else 0
        x = self.pad + c * self.scale + gx + self.scale // 2
        y = self.pad + r * self.scale + gy + self.scale // 2
        return x, y

    def set_label(self, text: str) -> None:
        self._label = text

    def show(self, frame: np.ndarray) -> None:
        pg = self._pg
        self._screen.fill(self.BG)
        rad = self.scale // 2 - 2
        for r in range(cfg.FACE_H):
            for c in range(cfg.FACE_W):
                x, y = self._pos(r, c)
                if frame[r, c]:
                    pg.draw.circle(self._screen, self.ON_GLOW, (x, y), rad + 3)
                    pg.draw.circle(self._screen, self.ON, (x, y), rad)
                else:
                    pg.draw.circle(self._screen, self.OFF, (x, y), rad)
        if self._label:
            surf = self._font.render(self._label, True, (200, 200, 210))
            self._screen.blit(surf, (self.pad, self._screen.get_height() - self._extra + 12))
        pg.display.flip()

    def blank(self) -> None:
        self.show(np.zeros((cfg.FACE_H, cfg.FACE_W), dtype=np.uint8))

    def close(self) -> None:
        try:
            self._pg.quit()
        except Exception:  # noqa: BLE001
            pass


# ─────────────────────────────────────────────────────────────────────────────
# بديل نصّي (بلا نافذة) — يرسم الإطار في الطرفية بأنصاف مكعّبات
# ─────────────────────────────────────────────────────────────────────────────

class ConsoleFaceSink:
    def __init__(self) -> None:
        self._last = None

    def show(self, frame: np.ndarray) -> None:
        key = frame.tobytes()
        if key == self._last:
            return
        self._last = key
        rows = []
        for r in range(0, cfg.FACE_H, 2):
            line = []
            for c in range(cfg.FACE_W):
                top = frame[r, c]
                bot = frame[r + 1, c] if r + 1 < cfg.FACE_H else 0
                line.append("█" if top and bot else "▀" if top else "▄" if bot else " ")
            rows.append("".join(line))
        print("\x1b[H\x1b[2J" + "\n".join(rows), flush=True)

    def blank(self) -> None:
        self.show(np.zeros((cfg.FACE_H, cfg.FACE_W), dtype=np.uint8))

    def close(self) -> None: ...
