"""
demo_rami/selftest.py — فحص الجاهزية قبل العرض
------------------------------------------------
شغّله قبل العرض بوقت كافٍ:  python -m demo_rami.selftest
يفحص كل مكوّن على حدة ويطبع ✓/✗ — كي لا تكتشف مشكلة أمام اللجنة.

    --full   يفحص أيضاً DeepFace فعلياً (تحميل نموذج ArcFace — بطيء أول مرة)
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

from demo_rami import config as cfg


def check(label: str, fn) -> bool:
    try:
        detail = fn()
        print(f"  ✓ {label}" + (f" — {detail}" if detail else ""))
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"  ✗ {label} — {exc}")
        return False


def main() -> None:
    from robot.camera_config import CAMERA_SOURCE
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true", help="فحص DeepFace فعلياً (بطيء)")
    ap.add_argument("--camera", default=CAMERA_SOURCE, help="فهرس أو رابط الكاميرا")
    args = ap.parse_args()

    print("\n🩺 فحص جاهزية عرض الدكتور رامي\n" + "─" * 50)
    results = []

    # 1) المفتاح والنماذج
    def _key():
        if not os.environ.get("OPENAI_API_KEY"):
            raise RuntimeError("OPENAI_API_KEY غير مضبوط")
        return "موجود"
    results.append(check("مفتاح OpenAI", _key))

    def _llm():
        from openai import OpenAI
        client = OpenAI()
        r = client.chat.completions.create(
            model=cfg.LLM_MODEL, max_tokens=5,
            messages=[{"role": "user", "content": "قل: جاهز"}])
        return f"{cfg.LLM_MODEL} ردّ: {r.choices[0].message.content!r}"
    results.append(check("النموذج اللغوي", _llm))

    def _tts():
        from openai import OpenAI
        client = OpenAI()
        with client.audio.speech.with_streaming_response.create(
                model=cfg.TTS_MODEL, voice=cfg.TTS_VOICE, input="جاهز") as resp:
            data = resp.read()
        return f"{cfg.TTS_MODEL} ({len(data)} bytes)"
    results.append(check("النطق (TTS)", _tts))

    # 2) الصوت محلياً
    def _mic():
        import sounddevice as sd
        dev = sd.query_devices(kind="input")
        return dev["name"]
    results.append(check("المايكروفون", _mic))

    def _pygame():
        import pygame
        pygame.mixer.init()
        pygame.mixer.quit()
        return "pygame mixer"
    results.append(check("مشغّل الصوت", _pygame))

    # 3) الرؤية
    def _camera():
        from robot.vision.camera import capture_image
        try:
            frame = capture_image(args.camera, warmup_frames=2)
            return f"إطار {frame.shape[1]}x{frame.shape[0]}"
        except Exception as e:
            raise RuntimeError(f"تعذرت القراءة: {e}")
    results.append(check("الكاميرا", _camera))

    def _haar():
        import cv2
        c = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        if c.empty():
            raise RuntimeError("ملف Haar مفقود")
        return "مكتشف الوجه للتتبّع"
    results.append(check("Haar cascade", _haar))

    if args.full:
        def _deepface():
            from demo_rami.face_id import DeepFaceRecognizer
            DeepFaceRecognizer().warmup()
            return "ArcFace محمَّل"
        results.append(check("DeepFace/ArcFace (--full)", _deepface))
    else:
        def _deepface_import():
            import deepface  # noqa: F401
            return "مستورد (استخدم --full لتحميل النموذج)"
        results.append(check("DeepFace (استيراد)", _deepface_import))

    # 4) العتاد
    def _esp32():
        from demo_rami.motor_link import MotorController, WifiTransport
        mc = MotorController(WifiTransport(cfg.ESP32_IP, timeout=2.0))
        try:
            if not mc.ping():
                raise RuntimeError("اتصل لكن لم يردّ PONG")
            return f"PONG من {cfg.ESP32_IP}"
        finally:
            mc.close()
    results.append(check("ESP32 (WiFi)", _esp32))

    # 5) قاعدة البيانات
    def _db():
        from demo_rami import db
        db.init_db()
        return f"{cfg.DB_PATH} ({db.count_patients()} مريض)"
    results.append(check("قاعدة بيانات الديمو", _db))

    print("─" * 50)
    ok = sum(results)
    print(f"النتيجة: {ok}/{len(results)}")
    if ok == len(results):
        print("🎉 كل شيء جاهز للعرض:  python -m demo_rami.doctor")
    else:
        print("⚠️ عالج بنود ✗ أعلاه. (فشل ESP32 وحده ليس مانعاً — يوجد وضع محاكاة --sim)")


if __name__ == "__main__":
    main()
