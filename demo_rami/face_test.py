"""
demo_rami/face_test.py — تجربة وجه «الدكتور رامي» وحده (بلا كاميرا/صوت/نموذج)
==========================================================================
هذه هي «التجربة التي تطبّقها بنفسك»: تعرض وتتحكّم في كل تعابير الوجه المتحركة
مباشرةً — على شاشة اللابتوب (محاكي) و/أو على الشاشات الحقيقية (ESP32 + MAX7219)،
دون تشغيل ديمو رامي بأكمله.

أمثلة التشغيل (من جذر المشروع):
  python -m demo_rami.face_test                     # محاكي على اللابتوب فقط (بلا عتاد)
  python -m demo_rami.face_test --both --serial COM5   # محاكي + الشاشات الحقيقية (USB)
  python -m demo_rami.face_test --both --ip 192.168.10.202   # محاكي + الشاشات (WiFi)
  python -m demo_rami.face_test --hardware --serial COM5 --no-window  # الشاشات فقط
  python -m demo_rami.face_test --cycle             # عرض تلقائي لكل التعابير (لتصوير فيديو)
  python -m demo_rami.face_test --follow            # الوجه يتبع الديمو الحيّ (شغّل doctor في نافذة أخرى)
  python -m demo_rami.face_test --calibrate --serial COM5   # معايرة هندسة اللوحات

التحكّم في نافذة المحاكي:
  المفاتيح 1..0 : اختر تعبيراً   |   ← → : السابق/التالي (كل التعابير)   |   مسافة: عرض تلقائي
  t : معاينة تحريك الفم (كلام)   |   + / - : سطوع الشاشات   |   q أو Esc: خروج
"""
from __future__ import annotations

import argparse
import sys
import time

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

import numpy as np

from demo_rami import config as cfg
from demo_rami import face_display as fd
from demo_rami.face import ALL_EXPRESSIONS, FaceAnimator, frame_to_ascii


# المفاتيح 1..9 ثم 0 تختار أول عشرة تعابير؛ البقية عبر الأسهم ←/→
HOTKEYS = ALL_EXPRESSIONS[:10]


def _legend() -> str:
    keys = "  ".join(f"{(i + 1) % 10}:{n}" for i, n in enumerate(HOTKEYS))
    rest = ", ".join(ALL_EXPRESSIONS[10:])
    return keys + (f"\n  (والبقية بالأسهم: {rest})" if rest else "")


# ─────────────────────────────────────────────────────────────────────────────
# بناء المصارف (محاكي / عتاد / كليهما) حسب الوسائط
# ─────────────────────────────────────────────────────────────────────────────

def build_sinks(args):
    """يُرجع (sink, pygame_sink|None, esp32_sink|None)."""
    pygame_sink = None
    esp32_sink = None
    sinks = []

    want_hw = args.hardware or args.both
    if want_hw:
        from demo_rami.motor_link import connect_motor
        motor = connect_motor(ip=args.ip, serial_port=args.serial, sim=args.sim)
        esp32_sink = fd.Esp32FaceSink(motor, brightness=args.brightness)
        sinks.append(esp32_sink)

    want_window = not args.no_window and (args.both or not args.hardware)
    if want_window and not args.console:
        try:
            pygame_sink = fd.PygameFaceSink()
            sinks.append(pygame_sink)
        except Exception as exc:  # noqa: BLE001
            print(f"[face_test] تعذّر فتح نافذة pygame ({exc}) — أعرض في الطرفية.")
    if args.console or (want_window and pygame_sink is None):
        sinks.append(fd.ConsoleFaceSink())

    if not sinks:
        sinks.append(fd.ConsoleFaceSink())
    sink = sinks[0] if len(sinks) == 1 else fd.FanoutFaceSink(*sinks)
    return sink, pygame_sink, esp32_sink


# ─────────────────────────────────────────────────────────────────────────────
# حلقة تفاعلية (نافذة pygame): مفاتيح لاختيار التعبير + عرض تلقائي اختياري
# ─────────────────────────────────────────────────────────────────────────────

def run_interactive(args, sink, pygame_sink, esp32_sink) -> None:
    import pygame

    keymap = {getattr(pygame, f"K_{(i + 1) % 10}"): n for i, n in enumerate(HOTKEYS)}
    anim = FaceAnimator()
    anim.set_expression(args.start if args.start in ALL_EXPRESSIONS else "neutral")
    idx = ALL_EXPRESSIONS.index(anim.name)
    cycling = args.cycle
    talking = False
    brightness = args.brightness if args.brightness is not None else cfg.FACE_BRIGHTNESS
    clock = pygame.time.Clock()
    next_switch = time.time() + args.cycle_secs

    print("\nالتعابير:", _legend())
    print("← →: تنقّل  |  مسافة: عرض تلقائي  |  t: معاينة الكلام  |  + -: سطوع  |  q/Esc: خروج\n")

    running = True
    while running:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False
                elif e.key == pygame.K_SPACE:
                    cycling = not cycling
                    next_switch = time.time() + args.cycle_secs
                elif e.key in keymap:
                    anim.set_expression(keymap[e.key]); idx = ALL_EXPRESSIONS.index(anim.name)
                    cycling = False
                elif e.key == pygame.K_RIGHT:
                    idx = (idx + 1) % len(ALL_EXPRESSIONS); anim.set_expression(ALL_EXPRESSIONS[idx]); cycling = False
                elif e.key == pygame.K_LEFT:
                    idx = (idx - 1) % len(ALL_EXPRESSIONS); anim.set_expression(ALL_EXPRESSIONS[idx]); cycling = False
                elif e.key == pygame.K_t:                # معاينة تحريك الفم (lip-sync)
                    talking = not talking; anim.set_talking(talking)
                elif e.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                    brightness = min(15, brightness + 1)
                    if esp32_sink: esp32_sink.set_brightness(brightness)
                elif e.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                    brightness = max(0, brightness - 1)
                    if esp32_sink: esp32_sink.set_brightness(brightness)

        if cycling and time.time() >= next_switch:
            idx = (idx + 1) % len(ALL_EXPRESSIONS)
            anim.set_expression(ALL_EXPRESSIONS[idx])
            next_switch += args.cycle_secs

        frame = anim.render()
        if pygame_sink is not None:
            mode = "عرض تلقائي" if cycling else "مفاتيح 1-0"
            tag = " 💬" if talking else ""
            pygame_sink.set_label(f"{anim.name}{tag}    [{mode}]")
        sink.show(frame)
        clock.tick(args.fps)

    sink.blank()
    sink.close()


# ─────────────────────────────────────────────────────────────────────────────
# حلقة تلقائية بلا نافذة (عتاد فقط أو طرفية): تدوير كل التعابير + Ctrl+C للخروج
# ─────────────────────────────────────────────────────────────────────────────

def run_tune(args, esp32_sink) -> None:
    """موالِف موجّه لاصطلاح وحدة MAX7219 الداخلي: يجرّب التركيبات الثمانية
    (transpose × bit_reverse × row_reverse) ويعرض حرف F على الشاشات؛ اختَر التركيبة
    التي يظهر فيها F منتصباً صحيحاً (غير مبدَّل ولا معكوس)."""
    if esp32_sink is None:
        print("❌ الموالِف يحتاج عتاداً. أضف --serial COMx أو --ip <عنوان>.")
        return
    glyph = _f_glyph()
    print("\n" + "═" * 64)
    print("  موالِف وحدة MAX7219 — هكذا يجب أن يظهر F (منتصب، غير معكوس):")
    print("═" * 64)
    print(frame_to_ascii(glyph))
    print("\nسأجرّب 8 تركيبات. لكلٍّ انظر للشاشات واختر:")
    print("  y = هذه صحيحة  |  Enter = جرّب التالية  |  q = خروج\n")
    combos = [(t, b, v) for t in (False, True) for b in (False, True) for v in (False, True)]
    chosen = None
    for (t, b, v) in combos:
        cfg.FACE_TRANSPOSE, cfg.FACE_BIT_REVERSE, cfg.FACE_ROW_REVERSE = t, b, v
        esp32_sink._last_hex = None            # أجبر إعادة الإرسال رغم ثبات الإطار
        esp32_sink.show(glyph)
        try:
            ans = input(f"  transpose={t}  bit_reverse={b}  row_reverse={v}  →  F صحيح؟ "
                        "(y / Enter / q) ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            break
        if ans == "y":
            chosen = (t, b, v); break
        if ans == "q":
            break
    esp32_sink.blank()
    esp32_sink.close()
    if chosen:
        t, b, v = chosen
        print("\n✅ ضع هذه القيم في config.py ثم أكّد بالوجه:")
        print(f"    FACE_TRANSPOSE = {t}")
        print(f"    FACE_BIT_REVERSE = {b}")
        print(f"    FACE_ROW_REVERSE = {v}")
        print("    python -m demo_rami.face_test --both --serial COMx")
    else:
        print("\nلم تُختَر تركيبة. أعِد --tune أو أخبرني بما رأيت.")


def run_follow(args, sink, pygame_sink) -> None:
    """الوجه يتبع الديمو الحيّ: يقرأ expression.json (يكتبه doctor.py) ويعرضه على
    اللابتوب — فتختبر تدفّق النموذج كاملاً (تعبير + كلام) بلا عتاد. شغّل الديمو في
    نافذة و`face_test --follow` في أخرى."""
    anim = FaceAnimator()
    period = 1.0 / max(1, args.fps)
    print("\n[face_test] وضع المتابعة: الوجه يتبع الديمو الحيّ. "
          + ("q/Esc للخروج." if pygame_sink is not None else "Ctrl+C للخروج."))
    running = True
    try:
        while running:
            if pygame_sink is not None:
                import pygame
                for e in pygame.event.get():
                    if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN
                                                 and e.key in (pygame.K_q, pygame.K_ESCAPE)):
                        running = False
            st = face.read_state()
            anim.set_expression(st["expression"]); anim.set_talking(st["talking"])
            if pygame_sink is not None:
                pygame_sink.set_label(f"{anim.name}{' 💬' if st['talking'] else ''}   [follow]")
            sink.show(anim.render())
            time.sleep(period)
    except KeyboardInterrupt:
        pass
    finally:
        sink.blank(); sink.close()


def run_headless_cycle(args, sink) -> None:
    anim = FaceAnimator()
    idx = 0
    period = 1.0 / max(1, args.fps)
    next_switch = time.time() + args.cycle_secs
    print("\n[face_test] عرض تلقائي (بلا نافذة). Ctrl+C للإيقاف.")
    print("التعابير بالترتيب:", ", ".join(ALL_EXPRESSIONS), "\n")
    anim.set_expression(ALL_EXPRESSIONS[idx])
    try:
        while True:
            if time.time() >= next_switch:
                idx = (idx + 1) % len(ALL_EXPRESSIONS)
                anim.set_expression(ALL_EXPRESSIONS[idx])
                print(f"  → {anim.name}")
                next_switch += args.cycle_secs
            sink.show(anim.render())
            time.sleep(period)
    except KeyboardInterrupt:
        pass
    finally:
        sink.blank()
        sink.close()


# ─────────────────────────────────────────────────────────────────────────────
# المعايرة: تثبيت ترتيب السلسلة ثم التحقّق من الدوران/الانعكاس
# ─────────────────────────────────────────────────────────────────────────────

def _f_glyph() -> np.ndarray:
    """حرف «F» في كل رُبع 8×8 — غير متماثل تحت الدوران والانعكاس، فيكشف أي خطأ
    توجيه فوراً. عرضٌ صحيح = أربعة أحرف F منتصبة مقروءة."""
    F8 = np.zeros((8, 8), dtype=np.uint8)
    for c in range(6):
        F8[0, c] = 1                     # الضلع العلوي
    for r in range(1, 7):
        F8[r, 0] = 1                     # العمود الأيسر
    for c in range(4):
        F8[3, c] = 1                     # الضلع الأوسط
    frame = np.zeros((cfg.FACE_H, cfg.FACE_W), dtype=np.uint8)
    for (y, x) in [(0, 0), (0, 8), (8, 0), (8, 8)]:
        frame[y:y + 8, x:x + 8] = F8
    return frame


def run_calibrate(args, esp32_sink) -> None:
    if esp32_sink is None:
        print("❌ المعايرة تحتاج عتاداً. أضف --serial COMx أو --ip <عنوان>.")
        return

    print("\n" + "═" * 64)
    print("  معايرة شاشات الوجه — خطوتان")
    print("═" * 64)

    # ── المرحلة 1: ترتيب السلسلة ──────────────────────────────────────────────
    print("\n[1/2] ترتيب السلسلة: ستضيء لوحة واحدة كل مرة. لاحظ أي لوحة فيزيائية"
          "\n      تضيء لكل رقم جهاز (device)، وهذا يحدّد ترتيب العناصر في"
          "\n      config.FACE_PANELS (device 0 = العنصر الأول في القائمة).\n")
    for i in range(4):
        esp32_sink.light_chain_device(i)
        try:
            input(f"  ● الآن يضيء الجهاز device {i}. أي لوحة فيزيائية؟ "
                  f"(اكتب ملاحظة ثم Enter للتالي) ")
        except (EOFError, KeyboardInterrupt):
            esp32_sink.blank(); return
    esp32_sink.blank()
    print("\n      الترتيب الحالي في الإعدادات (device i → موضع/دوران):")
    for i, p in enumerate(cfg.FACE_PANELS):
        pos = {(0, 8): "أسفل-يسار", (8, 8): "أسفل-يمين",
               (8, 0): "أعلى-يمين", (0, 0): "أعلى-يسار"}.get((p["x"], p["y"]), "?")
        print(f"        device {i}: x={p['x']} y={p['y']} ({pos}) rotate={p['rotate']} mirror={p['mirror']}")
    print("      لو اختلف الترتيب الفعلي: أعِد ترتيب عناصر FACE_PANELS ليطابق ما رأيت.")

    # ── المرحلة 2: الدوران/الانعكاس ───────────────────────────────────────────
    print("\n[2/2] التوجيه: سأعرض حرف «F» في كل رُبع. العرض الصحيح = أربعة F منتصبة"
          "\n      ومقروءة. لو ظهر أي رُبع مقلوباً/مدوّراً/معكوساً، عدّل rotate (0/90/"
          "\n      180/270) و/أو mirror لذلك الجهاز في config.FACE_PANELS.\n")
    print("      (اضغط Ctrl+C لإنهاء المعايرة)\n")
    glyph = _f_glyph()
    print(frame_to_ascii(glyph))
    print("\n      ↑ هكذا يجب أن يظهر على الشاشات تماماً.")
    try:
        while True:
            esp32_sink.show(glyph)
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        esp32_sink.blank()
        esp32_sink.close()
    print("\n[face_test] انتهت المعايرة. عدّل config.FACE_PANELS ثم أعِد التشغيل للتأكيد.")


# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    ap = argparse.ArgumentParser(description="تجربة وجه الدكتور رامي (محاكي/عتاد/معايرة)")
    ap.add_argument("--hardware", action="store_true", help="شغّل على الشاشات الحقيقية (ESP32)")
    ap.add_argument("--both", action="store_true", help="محاكي اللابتوب + الشاشات الحقيقية معاً")
    ap.add_argument("--no-window", action="store_true", help="بلا نافذة محاكي")
    ap.add_argument("--console", action="store_true", help="اعرض في الطرفية بدل نافذة pygame")
    ap.add_argument("--calibrate", action="store_true", help="معايرة ترتيب/مواضع اللوحات (يحتاج عتاداً)")
    ap.add_argument("--tune", action="store_true", help="موالِف اصطلاح وحدة MAX7219 الداخلي (يحتاج عتاداً)")
    ap.add_argument("--follow", action="store_true", help="اتبع الديمو الحيّ (اعرض expression.json)")
    ap.add_argument("--cycle", action="store_true", help="ابدأ بالعرض التلقائي لكل التعابير")
    ap.add_argument("--cycle-secs", type=float, default=3.0, help="ثوانٍ لكل تعبير في العرض التلقائي")
    ap.add_argument("--start", default="neutral", help="التعبير الأول")
    ap.add_argument("--fps", type=int, default=24, help="إطارات المعاينة/الثانية")
    ap.add_argument("--brightness", type=int, default=None, help="سطوع الشاشات (0..15)")
    ap.add_argument("--ip", default=None, help=f"عنوان ESP32 (افتراضي {cfg.ESP32_IP})")
    ap.add_argument("--serial", default=None, help="منفذ USB Serial (مثل COM5)")
    ap.add_argument("--sim", action="store_true", help="بلا عتاد فعلي (محاكاة الإرسال)")
    args = ap.parse_args()

    cfg.ensure_data_dir()

    if args.calibrate or args.tune:
        _, _, esp32_sink = build_sinks(argparse.Namespace(
            **{**vars(args), "hardware": True, "both": False, "no_window": True, "console": False}))
        (run_tune if args.tune else run_calibrate)(args, esp32_sink)
        return

    sink, pygame_sink, esp32_sink = build_sinks(args)
    try:
        if args.follow:
            run_follow(args, sink, pygame_sink)
        elif pygame_sink is not None:
            run_interactive(args, sink, pygame_sink, esp32_sink)
        else:
            run_headless_cycle(args, sink)
    finally:
        try:
            sink.blank(); sink.close()
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    main()
