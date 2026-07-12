"""
demo_rami/doctor.py — نقطة تشغيل عرض «الدكتور رامي»
----------------------------------------------------
العملية الرئيسية: تُقلع عملية الرؤية (منفصلة، كي لا تُثقل هنا)، تنتظر مريضاً أمام
الكاميرا، تلوّح له بالذراع، ثم تدير الحوار: سمع (OpenAI STT) → عقل (gpt-4o مع
أدوات) → نطق (OpenAI TTS). عند خلوّ الإطار مدة كافية تُقفل الزيارة وتُحفظ وتعود
للانتظار — جلسة تلو جلسة حتى Ctrl+C.

التشغيل (من جذر المشروع، بعد set OPENAI_API_KEY=...):
    python -m demo_rami.doctor                    # العرض الكامل
    python -m demo_rami.doctor --sim              # بلا ESP32 (محاكاة المحركات)
    python -m demo_rami.doctor --text             # كتابة بدل المايك (تجربة سريعة)
    python -m demo_rami.doctor --mute             # بلا نطق (طباعة فقط)
    python -m demo_rami.doctor --no-vision        # بلا كاميرا (يفترض مريضاً واحداً مجهولاً)
    python -m demo_rami.doctor --serial COM5      # ESP32 عبر USB بدل WiFi
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

from demo_rami import config as cfg
from demo_rami import db, face, ipc
from demo_rami.brain import DrRami

PROJECT_ROOT = Path(__file__).resolve().parent.parent


# ─────────────────────────────────────────────────────────────────────────────
# الحضور (ما تراه الكاميرا)
# ─────────────────────────────────────────────────────────────────────────────

def read_presence(no_vision: bool) -> dict | None:
    """آخر حالة حضور حيّة، أو None إن كانت الرؤية متوقفة/لم تجهز بعد."""
    if no_vision:
        return {"people": [], "unknown": 1}     # افتراض: مريض واحد مجهول أمامنا
    return ipc.read_json(cfg.PRESENCE_PATH, max_age_s=cfg.PRESENCE_STALE_S)


def signature(p: dict) -> tuple:
    return (tuple(sorted(x["id"] for x in p.get("people", []))), int(p.get("unknown", 0)))


def presence_text(p: dict) -> str:
    """وصف الحضور للنموذج (بالإنجليزية — لغة البرومبت؛ النطق يتبع لغة المريض)."""
    people = p.get("people", [])
    unknown = int(p.get("unknown", 0))
    if not people and unknown == 0:
        return "The camera sees nobody."
    parts = [f"{x['name']} (known patient, patient_id={x['id']})" for x in people]
    if unknown:
        parts.append(f"{unknown} unknown person(s)")
    return "The camera sees: " + " ; ".join(parts) + "."


def is_empty(p: dict | None) -> bool:
    return p is None or (not p.get("people") and not int(p.get("unknown", 0)))


# ─────────────────────────────────────────────────────────────────────────────
# جلسة واحدة (مريض واحد)
# ─────────────────────────────────────────────────────────────────────────────

def say(speaker, text: str) -> None:
    """انطق مع تحريك الفم (lip-sync): talking=True طوال النطق ثم False عند الصمت."""
    face.set_talking(True)
    try:
        speaker.speak(text)
    finally:
        face.set_talking(False)


def run_session(brain: DrRami, listen, speaker, args, first_presence: dict) -> None:
    if not args.no_vision:
        ipc.send_command(cfg.GESTURE_REQUEST_PATH, {"gesture": "wave"})  # 👋 يتزامن مع الترحيب
    face.set_expression("happy")            # يستيقظ من النوم مبتسماً للترحيب

    opening = brain.start_session(presence_text(first_presence))
    print(f"\n🤖 د. رامي: {opening}")
    say(speaker, opening)

    last_sig = signature(first_presence)
    silent_turns = 0
    last_speech = time.time()   # آخر مرة سمعنا فيها كلاماً من المريض

    while True:
        # ── ماذا ترى الكاميرا الآن؟ ──────────────────────────────────────────
        # مغادرة الإطار لا تُنهي الجلسة (قد يبتعد المريض قليلاً ويعود) —
        # النهاية فقط بوداع المريض أو بصمت SILENCE_END_SESSION_S.
        p = read_presence(args.no_vision)
        if not args.no_vision and not is_empty(p):
            sig = signature(p)
            if sig != last_sig:
                last_sig = sig
                brain.vision_update(presence_text(p))

        # ── اسمع المريض ──────────────────────────────────────────────────────
        face.set_expression("listening")    # وجه منتبه أثناء السمع
        text = listen(brain.language)
        if not text:
            if time.time() - last_speech >= cfg.SILENCE_END_SESSION_S:
                mins = int(cfg.SILENCE_END_SESSION_S // 60)
                print(f"\n🕐 لا كلام منذ {mins} دقائق — إقفال الزيارة والعودة للانتظار.")
                brain.force_save(f"صمت {mins} دقائق")
                return
            silent_turns += 1
            if silent_turns <= 2 and not is_empty(p):
                retry = ("لم أسمعك جيداً، تفضّل من جديد."
                         if brain.language == "ar" else
                         "I didn't catch that, please repeat."
                         if brain.language == "en" else
                         "لم أسمعك جيداً. I didn't catch that — please repeat.")
                print(f"🤖 د. رامي: {retry}")
                say(speaker, retry)
            continue
        silent_turns = 0
        last_speech = time.time()
        print(f"\n🧑 المريض: {text}")

        # ── فكّر وردّ ────────────────────────────────────────────────────────
        face.set_expression("thinking")     # وجه مفكّر أثناء المعالجة (STT انتهى، النموذج يعمل)
        reply = brain.user_says(text)
        face.set_expression(brain.expression)   # عُد لتعبير النموذج المزاجي (أو محايد)
        print(f"🤖 د. رامي: {reply}")
        say(speaker, reply)

        if brain.ended:
            brain.force_save("انتهت الجلسة")     # شبكة أمان إن نسي النموذج save_visit
            return


# ─────────────────────────────────────────────────────────────────────────────
# التشغيل
# ─────────────────────────────────────────────────────────────────────────────

def spawn_vision(args) -> subprocess.Popen | None:
    if args.no_vision:
        return None
    cmd = [sys.executable, "-m", "demo_rami.vision_process",
           "--camera", str(args.camera)]
    if args.serial:
        cmd += ["--serial", args.serial]
    elif args.ip:
        cmd += ["--ip", args.ip]
    if args.sim:
        cmd += ["--sim"]
    if args.no_display:
        cmd += ["--no-display"]
    env = dict(os.environ, TF_CPP_MIN_LOG_LEVEL="2")
    cfg.ensure_data_dir()
    log = open(cfg.VISION_LOG_PATH, "w", encoding="utf-8")   # noqa: SIM115 - يعيش مع العملية
    proc = subprocess.Popen(cmd, cwd=PROJECT_ROOT, env=env,
                            stdout=log, stderr=subprocess.STDOUT)
    print(f"[doctor] أُقلعت عملية الرؤية (pid={proc.pid}) — سجلّها: {cfg.VISION_LOG_PATH}")
    return proc


def build_io(args, client):
    """يُرجع (listen(language)->str, speaker)."""
    if args.text:
        def listen(_lang):
            try:
                return input("\n⌨️  المريض: ").strip()
            except (EOFError, KeyboardInterrupt):
                raise KeyboardInterrupt
        speaker = None
    else:
        from demo_rami.voice_io import MicRecorder, OpenAISTT
        recorder, stt = MicRecorder(), OpenAISTT(client)

        def listen(lang):
            wav = recorder.record()
            if wav is None:
                return ""
            t0 = time.perf_counter()
            text = stt.transcribe(wav, language=lang)
            print(f"   ⏱ STT: {time.perf_counter() - t0:.1f}s")
            return text
        speaker = None

    if args.mute or args.text:
        from demo_rami.voice_io import PrintSpeaker
        speaker = PrintSpeaker()
    else:
        from demo_rami.voice_io import Speaker
        speaker = Speaker(client)
    return listen, speaker


def main() -> None:
    from robot.camera_config import CAMERA_SOURCE
    ap = argparse.ArgumentParser(description="عرض الدكتور رامي — طبيب روبوت (ديمو)")
    ap.add_argument("--camera", default=CAMERA_SOURCE, help="فهرس أو رابط الكاميرا")
    ap.add_argument("--ip", default=None, help=f"عنوان ESP32 (افتراضي {cfg.ESP32_IP})")
    ap.add_argument("--serial", default=None, help="منفذ USB Serial بدل WiFi (مثل COM5)")
    ap.add_argument("--sim", action="store_true", help="محاكاة المحركات (بلا ESP32)")
    ap.add_argument("--text", action="store_true", help="كتابة بدل المايك")
    ap.add_argument("--mute", action="store_true", help="طباعة بدل النطق")
    ap.add_argument("--no-vision", action="store_true", help="بلا كاميرا")
    ap.add_argument("--no-display", action="store_true", help="بلا نافذة كاميرا")
    args = ap.parse_args()

    if not os.environ.get("OPENAI_API_KEY"):
        print("❌ متغير البيئة OPENAI_API_KEY غير مضبوط.  set OPENAI_API_KEY=sk-...")
        sys.exit(1)

    from openai import OpenAI
    client = OpenAI()

    cfg.ensure_data_dir()
    for leftover in (cfg.GESTURE_REQUEST_PATH, cfg.ENROLL_REQUEST_PATH):
        try:
            leftover.unlink()        # أوامر معلّقة من تشغيل سابق لا تُنفَّذ الآن
        except OSError:
            pass
    db.init_db()
    print(f"[doctor] قاعدة بيانات الديمو: {cfg.DB_PATH} ({db.count_patients()} مريض مسجّل)")

    vision_proc = spawn_vision(args)
    listen, speaker = build_io(args, client)

    print("\n" + "═" * 60)
    print("  🩺 الدكتور رامي جاهز — نموذج:", cfg.LLM_MODEL)
    print("═" * 60)

    try:
        while True:
            # ── الانتظار: لا أحد أمام الكاميرا = الطبيب ينتظر ────────────────
            waiting_printed = False
            face.set_expression("sleeping")     # نائم مغمض العينين ريثما يصل مريض
            while True:
                p = read_presence(args.no_vision)
                if p is not None and not is_empty(p):
                    break
                if not waiting_printed:
                    print("\n⏳ بانتظار مريض أمام الكاميرا ..."
                          if p is not None else
                          "\n⏳ بانتظار جاهزية الرؤية (تحميل النماذج) ثم مريضاً أمام الكاميرا ...")
                    waiting_printed = True
                if vision_proc is not None and vision_proc.poll() is not None:
                    print(f"❌ عملية الرؤية توقفت — راجع {cfg.VISION_LOG_PATH}")
                    return
                time.sleep(cfg.PRESENCE_POLL_S)

            print(f"\n🚶 وصل: {presence_text(p)}")
            brain = DrRami(client)
            try:
                run_session(brain, listen, speaker, args, p)
            finally:
                if not brain.visit_saved and (brain.differential or brain.current_patient_id):
                    brain.force_save("خروج غير متوقّع")
            print("\n" + "─" * 60 + "\n  ✅ انتهت الزيارة — عودة للانتظار\n" + "─" * 60)
            if args.no_vision:
                try:
                    input("\n⏎ اضغط Enter لجلسة جديدة (Ctrl+C للخروج) ...")
                except EOFError:
                    break
            else:
                # لا نفتح جلسة جديدة فوراً لنفس الشخص الذي ودّعنا للتو: ننتظر أن
                # يخلو الإطار أو يتغيّر الحاضرون، وبعد مهلة قصوى نقبل أي مريض
                end_p = read_presence(args.no_vision)
                end_sig = signature(end_p) if end_p else None
                if end_sig and not is_empty(end_p):
                    t0 = time.time()
                    while time.time() - t0 < cfg.POST_SESSION_RESET_S:
                        p2 = read_presence(args.no_vision)
                        if p2 is None or is_empty(p2) or signature(p2) != end_sig:
                            break
                        time.sleep(cfg.PRESENCE_POLL_S)
    except KeyboardInterrupt:
        print("\n[doctor] إيقاف بواسطة المستخدم.")
    finally:
        if speaker is not None:
            speaker.close()
        if vision_proc is not None and vision_proc.poll() is None:
            vision_proc.terminate()
            try:
                vision_proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                vision_proc.kill()
        print("[doctor] تم الإنهاء.")


if __name__ == "__main__":
    main()
