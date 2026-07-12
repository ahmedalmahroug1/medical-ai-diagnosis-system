"""
demo_rami/face.py
-----------------
محرّك تعابير وجه «الدكتور رامي» على شاشة 16×16 (أربع لوحات MAX7219 مقاس 8×8 في
تشكيل 2×2). هذا الملف **لا يعرف العتاد إطلاقاً**: كل ما يفعله هو إنتاج «إطار»
منطقي 16×16 (مصفوفة numpy، 1 = بكسل مضيء) لكل لحظة زمنية. مَن يعرض الإطار طبقةٌ
منفصلة (`face_display.py`): نافذة pygame على اللابتوب، أو الشاشات الحقيقية عبر
ESP32 — بنفس الرسوم تماماً. هذا الفصل هو ما يجعل «التجربة اطبقها بنفسي» ممكنة بلا
أي عتاد.

لماذا محرّك إجرائي (procedural) لا صور جامدة؟ لأن أحمد طلب حركة حيّة: رمش عشوائي،
نظرة تنتقل يميناً/يساراً، دموع تنزل عند الحزن، نقاط تفكير تتحرّك… فكل تعبير يُبنى
من عناصر (عينان + فم + حواجب + إضافات) تتحرّك مع الزمن، بدل bitmap ثابت.

التعابير:
  المزاجية (يتحكّم بها النموذج عبر أداة set_expression):
    neutral, happy, caring, sad, angry, surprised, wink
  الحالات التلقائية (تضبطها عملية الدكتور من حالة الروبوت):
    sleeping (بالانتظار)، listening (أثناء السمع)، thinking (أثناء المعالجة)

التنسيق بين العمليتين: عملية الدكتور تكتب اسم التعبير في expression.json (أحدث
تعبير يفوز)، وخيط الوجه في عملية الرؤية يقرأه كل إطار — نفس نمط presence.json.
"""
from __future__ import annotations

import math
import random
import time

import numpy as np

from demo_rami import config as cfg
from demo_rami import ipc

H, W = cfg.FACE_H, cfg.FACE_W          # 16 × 16

# ── هندسة الوجه على الشبكة 16×16 (عينان في النصف العلوي، فم في السفلي) ────────
EYE_CY = 6            # مركز صفّ العينين
L_EYE_X = 3           # أقصى يسار العين اليسرى (تشغل الأعمدة 3..6)
R_EYE_X = 9           # العين اليمنى (الأعمدة 9..12) — متناظرتان حول العمود 7.5
MOUTH_CY = 12         # مركز صفّ الفم (يستعمل 11..13)

# التعابير التي يُسمح للنموذج باختيارها (المزاجية فقط — الحالات التلقائية ليست هنا)
MODEL_EXPRESSIONS = ["neutral", "happy", "caring", "sad", "angry", "surprised", "wink",
                     "confused", "worried", "tired", "reassure"]
# كل التعابير المعروفة (المزاجية + التلقائية)
ALL_EXPRESSIONS = MODEL_EXPRESSIONS + ["sleeping", "listening", "thinking"]


# ─────────────────────────────────────────────────────────────────────────────
# عناصر رسم أوّلية على الإطار (f = مصفوفة 16×16؛ نتجاهل أي بكسل خارج الحدود)
# ─────────────────────────────────────────────────────────────────────────────

def _px(f: np.ndarray, r: int, c: int) -> None:
    if 0 <= r < H and 0 <= c < W:
        f[r, c] = 1


def _eye_open(f, x0, cy, dx=0, dy=0, open_amt=1.0):
    """عين مفتوحة: كتلة مستديرة 4×4. open_amt<1 يغلقها تدريجياً (رمش)."""
    x0 += dx; cy += dy
    if open_amt <= 0.18:                         # مغلقة تماماً = خطّ أفقي
        for c in range(x0, x0 + 4):
            _px(f, cy, c)
        return
    if open_amt < 0.55:                          # نصف مغلقة (منتصف الرمشة)
        for c in range(x0, x0 + 4):
            _px(f, cy - 1, c); _px(f, cy, c)
        return
    for c in (x0 + 1, x0 + 2):                    # مفتوحة كاملة
        _px(f, cy - 2, c); _px(f, cy + 1, c)
    for c in range(x0, x0 + 4):
        _px(f, cy - 1, c); _px(f, cy, c)


def _eye_happy(f, x0, cy, dx=0, dy=0):
    """عين سعيدة: قوس «^» (قمة للأعلى) — عين مبتسمة."""
    x0 += dx; cy += dy
    _px(f, cy - 1, x0 + 1); _px(f, cy - 1, x0 + 2)
    _px(f, cy, x0);         _px(f, cy, x0 + 3)


def _eye_wide(f, x0, cy, dx=0, dy=0):
    """عين متّسعة: مربّع مجوّف 4×4 (دهشة)."""
    x0 += dx; cy += dy
    for c in range(x0, x0 + 4):
        _px(f, cy - 2, c); _px(f, cy + 1, c)
    for r in (cy - 1, cy):
        _px(f, r, x0); _px(f, r, x0 + 3)


def _eye_angry(f, x0, cy, side):
    """عين غاضبة: كتلة ضيّقة سفلية + حاجب مائل نحو الأنف (شكل «>‏<»)."""
    for c in range(x0, x0 + 4):
        _px(f, cy, c)
    _px(f, cy + 1, x0 + 1); _px(f, cy + 1, x0 + 2)
    if side == "L":                              # الحاجب: خارجي-أعلى → داخلي-أسفل
        _px(f, cy - 3, x0);     _px(f, cy - 3, x0 + 1)
        _px(f, cy - 2, x0 + 2); _px(f, cy - 2, x0 + 3)
    else:
        _px(f, cy - 3, x0 + 3); _px(f, cy - 3, x0 + 2)
        _px(f, cy - 2, x0 + 1); _px(f, cy - 2, x0)


def _brow_sad(f, x0, cy, side):
    """حاجب حزين: داخلي-أعلى → خارجي-أسفل (عكس الغاضب)."""
    if side == "L":
        _px(f, cy - 3, x0 + 3); _px(f, cy - 3, x0 + 2)
        _px(f, cy - 2, x0 + 1); _px(f, cy - 2, x0)
    else:
        _px(f, cy - 3, x0);     _px(f, cy - 3, x0 + 1)
        _px(f, cy - 2, x0 + 2); _px(f, cy - 2, x0 + 3)


def _mouth(f, kind):
    cy = MOUTH_CY
    if kind == "smile":
        for c in (5, 10): _px(f, cy - 1, c)
        for c in range(6, 10): _px(f, cy, c)
    elif kind == "big_smile":
        for c in (4, 11): _px(f, cy - 1, c)
        for c in (4, 5, 10, 11): _px(f, cy, c)
        for c in range(6, 10): _px(f, cy + 1, c)
    elif kind == "frown":
        for c in range(6, 10): _px(f, cy, c)
        for c in (5, 10): _px(f, cy + 1, c)
    elif kind == "flat":
        for c in range(5, 11): _px(f, cy, c)
    elif kind == "small":
        for c in (7, 8): _px(f, cy, c)
    elif kind == "open":                         # فم مفتوح «o» (دهشة)
        _px(f, cy - 1, 7); _px(f, cy - 1, 8)
        _px(f, cy, 6);     _px(f, cy, 9)
        _px(f, cy + 1, 7); _px(f, cy + 1, 8)
    elif kind == "grit":                         # فم مطبق بأسنان (غضب)
        for c in range(5, 11): _px(f, cy, c)
        for c in (5, 7, 9): _px(f, cy - 1, c)


def _tears(f, now):
    """دمعتان تنزلان من أسفل العينين (تعبير الحزن) — متعاقبتان."""
    for x, phase in ((L_EYE_X + 1, 0.0), (R_EYE_X + 2, 0.5)):
        p = ((now * 0.9) + phase) % 1.0          # 0..1 تكراراً
        r = int(round(8 + p * 6))                # من أسفل العين إلى قرب الفم
        _px(f, r, x)
        if p > 0.25:                             # ذيل قصير للقطرة
            _px(f, r - 1, x)


def _zzz(f, now):
    """حرف «z» صغير يطفو صعوداً قرب أعلى اليمين (تعبير النوم)."""
    drift = int((now % 2.4) / 2.4 * 4)           # يصعد 4 بكسلات ثم يعيد
    base_r, base_c = 3 - drift, 12               # يطفو فوق العينين المغلقتين
    for dr, dc in [(0, 0), (0, 1), (0, 2), (1, 1), (2, 0), (2, 1), (2, 2)]:
        _px(f, base_r + dr, base_c + dc)


def _think_dots(f, now):
    """ثلاث نقاط سفلية تُضاء تباعاً (. .. ...) أثناء التفكير."""
    n = int(now * 2) % 4                          # 0,1,2,3
    for i, c in enumerate((4, 7, 10)):
        if i < n:
            _px(f, 14, c)


def _mouth_talking(f, now):
    """فم يتحرّك أثناء الكلام (مغلق/مفتوح صغير/مفتوح واسع) بإيقاع طبيعي — lip-sync."""
    cy = MOUTH_CY
    ph = int(now * cfg.FACE_TALK_HZ) % 3
    if ph == 0:                                   # مغلق
        for c in range(6, 10): _px(f, cy, c)
    elif ph == 1:                                 # مفتوح صغير
        _px(f, cy - 1, 7); _px(f, cy - 1, 8)
        _px(f, cy, 6);     _px(f, cy, 9)
        _px(f, cy + 1, 7); _px(f, cy + 1, 8)
    else:                                         # مفتوح واسع
        for c in range(6, 10): _px(f, cy - 1, c)
        _px(f, cy, 5);  _px(f, cy, 10)
        for c in range(6, 10): _px(f, cy + 1, c)


def _heart(f, r0, c0, small=False):
    """قلب صغير مضيء (لتعبير الطمأنة) — عند r0,c0."""
    if small:
        pts = [(0, 0), (0, 2), (1, 0), (1, 1), (1, 2), (2, 1)]           # 3×3
    else:
        pts = [(0, 0), (0, 1), (0, 3), (0, 4),                            # 5×4
               (1, 0), (1, 1), (1, 2), (1, 3), (1, 4),
               (2, 1), (2, 2), (2, 3), (3, 2)]
    for dr, dc in pts:
        _px(f, r0 + dr, c0 + dc)


# ─────────────────────────────────────────────────────────────────────────────
# رسم تعبير كامل في إطار (given blink `open_amt` و نظرة `look` الأفقية)
# ─────────────────────────────────────────────────────────────────────────────

def draw_expression(name: str, now: float, open_amt: float, look: int) -> np.ndarray:
    f = np.zeros((H, W), dtype=np.uint8)

    if name == "sleeping":
        _eye_open(f, L_EYE_X, EYE_CY, open_amt=0.0)   # عينان مغلقتان (خطّان)
        _eye_open(f, R_EYE_X, EYE_CY, open_amt=0.0)
        _mouth(f, "small")
        _zzz(f, now)
        return f

    if name == "happy":
        _eye_happy(f, L_EYE_X, EYE_CY)
        _eye_happy(f, R_EYE_X, EYE_CY)
        _mouth(f, "big_smile")
        return f

    if name == "caring":                              # ابتسامة لطيفة + عينان ناعمتان
        _eye_open(f, L_EYE_X, EYE_CY, dx=look, open_amt=min(open_amt, 0.75))
        _eye_open(f, R_EYE_X, EYE_CY, dx=look, open_amt=min(open_amt, 0.75))
        _mouth(f, "smile")
        return f

    if name == "sad":
        _eye_open(f, L_EYE_X, EYE_CY, dy=1, open_amt=min(open_amt, 0.7))
        _eye_open(f, R_EYE_X, EYE_CY, dy=1, open_amt=min(open_amt, 0.7))
        _brow_sad(f, L_EYE_X, EYE_CY, "L")
        _brow_sad(f, R_EYE_X, EYE_CY, "R")
        _mouth(f, "frown")
        _tears(f, now)
        return f

    if name == "angry":
        _eye_angry(f, L_EYE_X, EYE_CY, "L")
        _eye_angry(f, R_EYE_X, EYE_CY, "R")
        _mouth(f, "grit")
        return f

    if name == "surprised":
        _eye_wide(f, L_EYE_X, EYE_CY)
        _eye_wide(f, R_EYE_X, EYE_CY)
        _mouth(f, "open")
        return f

    if name == "wink":                                # عين يسرى مفتوحة، يمنى غمزة
        _eye_open(f, L_EYE_X, EYE_CY, open_amt=open_amt)
        _eye_happy(f, R_EYE_X, EYE_CY)
        _mouth(f, "smile")
        return f

    if name == "listening":                           # منتبه: عينان مفتوحتان + نظرة تتبع
        _eye_open(f, L_EYE_X, EYE_CY, dx=look, open_amt=open_amt)
        _eye_open(f, R_EYE_X, EYE_CY, dx=look, open_amt=open_amt)
        _mouth(f, "small")
        return f

    if name == "thinking":                            # نظرة لأعلى-جانب + نقاط متحركة
        _eye_open(f, L_EYE_X, EYE_CY, dx=2, dy=-1, open_amt=open_amt)
        _eye_open(f, R_EYE_X, EYE_CY, dx=2, dy=-1, open_amt=open_amt)
        _mouth(f, "small")
        _think_dots(f, now)
        return f

    if name == "confused":                            # عين يسرى عادية، يمنى ضيّقة + حاجب مرفوع
        _eye_open(f, L_EYE_X, EYE_CY, open_amt=open_amt)
        for c in range(R_EYE_X, R_EYE_X + 4):
            _px(f, EYE_CY, c)                          # عين يمنى ضيّقة
        _px(f, EYE_CY + 1, R_EYE_X + 1); _px(f, EYE_CY + 1, R_EYE_X + 2)
        for c in range(R_EYE_X, R_EYE_X + 4):
            _px(f, EYE_CY - 3, c)                      # حاجب مرفوع فوقها
        for c, r in ((5, 12), (6, 12), (7, 11), (8, 11), (9, 12), (10, 12)):
            _px(f, r, c)                               # فم مائل/متموّج حائر
        return f

    if name == "worried":                             # حاجبان قلقان + فم «أوه» (بلا دموع)
        _eye_open(f, L_EYE_X, EYE_CY, open_amt=open_amt)
        _eye_open(f, R_EYE_X, EYE_CY, open_amt=open_amt)
        _brow_sad(f, L_EYE_X, EYE_CY, "L")
        _brow_sad(f, R_EYE_X, EYE_CY, "R")
        _mouth(f, "open")
        return f

    if name == "tired":                               # جفون ثقيلة + تثاؤب دوري
        _eye_open(f, L_EYE_X, EYE_CY, dy=1, open_amt=0.4)
        _eye_open(f, R_EYE_X, EYE_CY, dy=1, open_amt=0.4)
        if (now % 4.0) < 1.1:
            for c in range(6, 10):
                _px(f, MOUTH_CY - 1, c); _px(f, MOUTH_CY + 1, c)
            _px(f, MOUTH_CY, 5); _px(f, MOUTH_CY, 10)
        else:
            _mouth(f, "small")
        return f

    if name == "reassure":                            # عينان مبتسمتان + قلب ينبض فوقهما
        _eye_happy(f, L_EYE_X, EYE_CY)
        _eye_happy(f, R_EYE_X, EYE_CY)
        _mouth(f, "big_smile")
        _heart(f, 0, 6, small=(int(now * 2) % 2 == 0))
        return f

    # neutral (والافتراضي لأي اسم غير معروف)
    _eye_open(f, L_EYE_X, EYE_CY, dx=look, open_amt=open_amt)
    _eye_open(f, R_EYE_X, EYE_CY, dx=look, open_amt=open_amt)
    _mouth(f, "flat")
    return f


# التعابير التي «تُغمِض» أصلاً — لا نطبّق عليها رمشاً/نظرة إضافية
_NO_BLINK = {"sleeping", "happy", "angry", "surprised", "wink", "tired"}
_NO_SACCADE = {"sleeping", "happy", "angry", "surprised", "wink", "thinking",
               "confused", "worried", "tired"}


# ─────────────────────────────────────────────────────────────────────────────
# المُحرّك: يحوّل «اسم تعبير» + الزمن إلى إطارات حيّة (رمش + نظرة عشوائية طبيعية)
# ─────────────────────────────────────────────────────────────────────────────

class FaceAnimator:
    """يحمل التعبير الحالي ويولّد إطاراً لكل لحظة، مضيفاً حركة طبيعية:
    رمش عشوائي متباعد، ونظرة تنتقل يميناً/يساراً بين الحين والآخر."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng or random.Random()
        self.name = cfg.DEFAULT_EXPRESSION
        self.talking = False       # فم يتحرّك أثناء الكلام (يضبطه الدكتور عبر الحالة)
        self.gaze = 0.0            # ميل نظر العينين نحو المريض (تضبطه الرؤية محلياً)
        self._blink_until = 0.0
        self._next_blink = 0.0
        self._look = 0
        self._sacc_until = 0.0
        self._next_sacc = 0.0

    def set_expression(self, name: str | None) -> None:
        if name and name in ALL_EXPRESSIONS:
            self.name = name

    def set_talking(self, talking: bool) -> None:
        self.talking = bool(talking)

    def set_gaze(self, dx: float) -> None:
        """ميل أفقي لنظر العينين (بالأعمدة)؛ تمرّره الرؤية من خطأ تتبّع الوجه."""
        self.gaze = float(dx)

    def _blink_amt(self, now: float) -> float:
        if self.name in _NO_BLINK:
            return 1.0
        if now >= self._next_blink and now >= self._blink_until:
            self._blink_until = now + cfg.FACE_BLINK_DUR
            self._next_blink = now + self._rng.uniform(*cfg.FACE_BLINK_EVERY)
        if now < self._blink_until:
            # منحنى إغلاق/فتح سلس عبر مدة الرمشة
            p = 1.0 - (self._blink_until - now) / cfg.FACE_BLINK_DUR
            return abs(math.cos(p * math.pi))    # 1→0→1
        return 1.0

    def _look_dx(self, now: float) -> int:
        # النظرة = ميل نحو المريض (gaze) + رمقة عشوائية طبيعية (saccade)
        base = 0
        if self.name not in _NO_SACCADE:
            if now >= self._next_sacc and now >= self._sacc_until:
                self._look = self._rng.choice([-2, -1, 1, 2])
                self._sacc_until = now + cfg.FACE_SACCADE_DUR
                self._next_sacc = now + self._rng.uniform(*cfg.FACE_SACCADE_EVERY)
            base = self._look if now < self._sacc_until else 0
        return int(max(-3, min(3, base + round(self.gaze))))

    def render(self, now: float | None = None) -> np.ndarray:
        now = time.time() if now is None else now
        f = draw_expression(self.name, now, self._blink_amt(now), self._look_dx(now))
        if self.talking and self.name != "sleeping":   # تراكب فم الكلام فوق أي تعبير
            f[11:15, 4:12] = 0
            _mouth_talking(f, now)
        return f


# ─────────────────────────────────────────────────────────────────────────────
# تنسيق بين العمليتين: الدكتور يكتب التعبير، الرؤية تقرأه (ملف JSON ذرّي)
# ─────────────────────────────────────────────────────────────────────────────

# حالة الوجه المشتركة (محلية لعملية الدكتور): يكتبها الدكتور، تقرأها الرؤية.
# الوجه (expression) والكلام (talking) حقلان مستقلّان فلا يمحو أحدهما الآخر.
_STATE = {"expression": cfg.DEFAULT_EXPRESSION, "talking": False}


def _write_state() -> None:
    """كتابة أفضل-جهد: قفل مزامنة عابر (OneDrive/مكافح فيروسات) على os.replace لا
    يجوز أن يوقف الحوار — نعيد المحاولة مرّتين ثم نتجاهل بهدوء (الوجه تجميلي)."""
    for _ in range(3):
        try:
            ipc.write_json_atomic(cfg.EXPRESSION_PATH, {**_STATE, "ts": time.time()})
            return
        except OSError:
            time.sleep(0.02)


def set_expression(name: str) -> None:
    """يضبط التعبير المزاجي/التلقائي (أداة النموذج أو حالة الدكتور). أحدثه يفوز."""
    if name in ALL_EXPRESSIONS:
        _STATE["expression"] = name
        _write_state()


def set_talking(talking: bool) -> None:
    """يضبطه الدكتور: True أثناء نطق رامي (الفم يتحرّك)، False عند الصمت."""
    _STATE["talking"] = bool(talking)
    _write_state()


def read_state(default: str = cfg.DEFAULT_EXPRESSION) -> dict:
    """تقرأه الرؤية كل إطار: {expression, talking}."""
    obj = ipc.read_json(cfg.EXPRESSION_PATH) or {}
    name = obj.get("expression")
    return {"expression": name if name in ALL_EXPRESSIONS else default,
            "talking": bool(obj.get("talking", False))}


def read_expression(default: str = cfg.DEFAULT_EXPRESSION) -> str:
    return read_state(default)["expression"]


# ─────────────────────────────────────────────────────────────────────────────
# اختبار ذاتي بلا أي عتاد: يطبع كل تعبير كـASCII (تحقّق سريع من الرسوم)
#   python -m demo_rami.face
# ─────────────────────────────────────────────────────────────────────────────

def frame_to_ascii(f: np.ndarray) -> str:
    lines = []
    for r in range(H):
        row = "".join("██" if f[r, c] else "· " for c in range(W))
        if r == H // 2:
            lines.append("─" * (W * 2))          # خطّ الفاصل بين النصف العلوي والسفلي
        lines.append(row)
    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    rng = random.Random(0)
    for name in ALL_EXPRESSIONS:
        anim = FaceAnimator(rng)
        anim.set_expression(name)
        # نلتقط لحظة تُظهر الحركة (رمش/دمعة/نقاط) بوضوح
        f = anim.render(now=0.3)
        print(f"\n=== {name} ===")
        print(frame_to_ascii(f))
