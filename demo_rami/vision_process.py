"""
demo_rami/vision_process.py
---------------------------
عملية الرؤية — منفصلة عن عملية الدكتور كي لا تُثقل عليها (طلب أحمد):

  1) تملك الكاميرا وحدها، وتتتبّع رأس المريض كل إطار بمكتشف Haar السريع
     (نفس منطق robot/head_tracking.py: تحكّم تناسبي على سيرفويْ pan/tilt).
  2) كل RECOGNIZE_EVERY_S تتعرّف على الهويات بـArcFace وتنشر «الحضور» إلى
     presence.json: الأسماء المعروفة + عدد المجهولين (تستهلكه عملية الدكتور).
  3) تملك اتصال الـESP32 وحدها (اتصالان متزامنان غير مضمونين)، فتنفّذ أيضاً
     أوامر الدكتور القادمة عبر ipc: التلويح (gesture_request) وتسجيل وجه مريض
     جديد (enroll_request — يُسجَّل أكبر وجه في الإطار بهوية المريض المطلوبة).

تشغيل مستقل:  python -m demo_rami.vision_process [--camera 0] [--ip X | --serial COM5 | --sim] [--no-display]
(عادةً تُقلعها عملية الدكتور تلقائياً — لا تشغّلها يدوياً إلا للتجربة.)
"""
from __future__ import annotations

import argparse
import sys
import threading
import time

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

from demo_rami import config as cfg
from demo_rami import face, ipc
from demo_rami import face_display as fd
from demo_rami.face_id import DeepFaceRecognizer, FaceRegistry
from demo_rami.motor_link import connect_motor, wave_arm


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def run(camera_manager, ip: str | None, serial_port: str | None,
        sim: bool, no_display: bool) -> None:
    import cv2

    cfg.ensure_data_dir()

    cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    if cascade.empty():
        print("[vision] تعذّر تحميل مكتشف الوجه Haar")
        return

    # لا نفتح VideoCapture، نعتمد على camera_manager الممرر

    print("[vision] تحميل نموذج ArcFace (أول مرة قد تأخذ لحظات) ...")
    recognizer = DeepFaceRecognizer()
    try:
        recognizer.warmup()
    except Exception as exc:  # noqa: BLE001
        print(f"[vision] تحذير: فشل التحميل المسبق ({exc}) — سيُحمَّل عند أول تعرّف.")
    registry = FaceRegistry()
    print(f"[vision] سجلّ الوجوه: {len(registry)} شخص معروف")

    motor = connect_motor(ip=ip, serial_port=serial_port, sim=sim)
    pan_cal, tilt_cal = motor.cal(cfg.PAN_SERVO), motor.cal(cfg.TILT_SERVO)
    pan, tilt = float(pan_cal.home), float(tilt_cal.home)
    sent_pan, sent_tilt = pan, tilt        # آخر زوايا أُرسلت فعلاً
    motor.home()

    # ── خيط الوجه: يقرأ التعبير الحالي (يكتبه الدكتور) ويحرّك شاشات MAX7219 ──────
    # نفس اتصال ESP32 (القفل داخل MotorController يُداخل إطارات الوجه مع أوامر
    # التتبّع/التلويح بأمان)؛ يرسل فقط الإطار الذي تغيّر فلا يزحم الاتصال.
    face_sink = fd.Esp32FaceSink(motor)
    face_animator = face.FaceAnimator()
    face_stop = threading.Event()
    gaze_holder = {"dx": 0.0}      # تكتبه حلقة التتبّع، يقرأه خيط الوجه (نظر نحو المريض)

    def face_loop() -> None:
        period = 1.0 / max(1, cfg.FACE_FPS)
        while not face_stop.is_set():
            st = face.read_state()                       # التعبير + الكلام (يكتبهما الدكتور)
            face_animator.set_expression(st["expression"])
            face_animator.set_talking(st["talking"])
            face_animator.set_gaze(gaze_holder["dx"])    # النظر نحو المريض
            try:
                face_sink.show(face_animator.render())
            except Exception:  # noqa: BLE001 - خلل عرض لا يوقف التتبّع
                pass
            time.sleep(period)

    threading.Thread(target=face_loop, daemon=True).start()
    print("[vision] خيط الوجه يعمل (تعابير LED على شاشات MAX7219).")

    last_recognize = 0.0
    last_track_send = 0.0
    ema_cx = ema_cy = None                 # مركز الوجه المنعَّم
    pending_enroll: dict | None = None
    presence_label = ""                    # سطر يُعرض على نافذة الكاميرا
    # حضور «لزج»: إخفاق تعرّف لحظي لا يُسقط الشخص — يسقط بعد PRESENCE_HOLD_TICKS
    present: dict[str, dict] = {}          # pid -> {"name","dist","misses"}
    unknown_held = 0
    unknown_misses = 0
    last_reinforce: dict[str, float] = {}  # pid -> آخر تعزيز للسجل
    print("[vision] جاهزة — تتبّع + تعرّف + نشر الحضور.")

    def enroll_burst(req: dict) -> bool:
        """التقط عدّة عيّنات متتابعة لوجه المريض الجديد (أمتن من لقطة واحدة)."""
        got = 0
        for _ in range(cfg.ENROLL_SAMPLES):
            f2 = camera_manager.read()
            if f2 is not None:
                try:
                    obs2 = recognizer.represent(f2)
                except Exception:  # noqa: BLE001
                    obs2 = []
                if obs2:
                    biggest = max(obs2, key=lambda o: o.area)
                    registry.enroll_embedding(biggest.embedding,
                                              req.get("name", ""), req.get("patient_id"))
                    got += 1
            time.sleep(cfg.ENROLL_SAMPLE_GAP_S)
        if got:
            print(f"[vision] سُجّل وجه: {req.get('name')} ({got} عيّنات)")
            # اعتبره حاضراً فوراً (بدل انتظار دورة تعرّف كاملة)
            present[req["patient_id"]] = {"name": req.get("name", ""), "dist": 0.0,
                                          "misses": 0}
        return got > 0

    try:
        while True:
            frame = camera_manager.read()
            if frame is None:
                time.sleep(0.05)
                continue
            h, w = frame.shape[:2]
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = cascade.detectMultiScale(
                gray, scaleFactor=1.2, minNeighbors=5,
                minSize=(cfg.MIN_FACE, cfg.MIN_FACE))

            # ── 1) تتبّع الرأس — هادئ: تنعيم + منطقة تجاهل + خطوة صغيرة +
            #       أوامر متباعدة زمنياً وبحدّ أدنى للتغيّر (يمنع «الرقص») ─────
            if len(faces) > 0:
                x, y, fw, fh = max(faces, key=lambda f: f[2] * f[3])
                cx, cy = x + fw / 2.0, y + fh / 2.0
                ema_cx = cx if ema_cx is None else cfg.EMA * ema_cx + (1 - cfg.EMA) * cx
                ema_cy = cy if ema_cy is None else cfg.EMA * ema_cy + (1 - cfg.EMA) * cy
                ex = (ema_cx - w / 2.0) / (w / 2.0)
                ey = (ema_cy - h / 2.0) / (h / 2.0)
                # عيّنا الوجه تنظران نحو المريض (نفس خطأ التتبّع الأفقي)
                gaze_holder["dx"] = _clamp(cfg.FACE_GAZE_DIR * ex * cfg.FACE_GAZE_GAIN,
                                           -cfg.FACE_GAZE_MAX, cfg.FACE_GAZE_MAX)
                if abs(ex) > cfg.DEADZONE:
                    pan += cfg.PAN_DIR * _clamp(cfg.KP_PAN * ex, -cfg.MAX_STEP, cfg.MAX_STEP)
                if abs(ey) > cfg.DEADZONE:
                    tilt += cfg.TILT_DIR * _clamp(cfg.KP_TILT * ey, -cfg.MAX_STEP, cfg.MAX_STEP)
                pan = _clamp(pan, pan_cal.min_angle, pan_cal.max_angle)
                tilt = _clamp(tilt, tilt_cal.min_angle, tilt_cal.max_angle)
                now_t = time.time()
                if now_t - last_track_send >= cfg.TRACK_INTERVAL_S:
                    moved = False
                    if abs(pan - sent_pan) >= cfg.MIN_MOVE_DEG:
                        motor.move(cfg.PAN_SERVO, pan)
                        sent_pan = pan
                        moved = True
                    if abs(tilt - sent_tilt) >= cfg.MIN_MOVE_DEG:
                        motor.move(cfg.TILT_SERVO, tilt)
                        sent_tilt = tilt
                        moved = True
                    if moved:
                        last_track_send = now_t
                if not no_display:
                    cv2.rectangle(frame, (x, y), (x + fw, y + fh), (0, 180, 160), 2)
            else:
                ema_cx = ema_cy = None      # وجه جديد يبدأ تنعيماً جديداً
                gaze_holder["dx"] *= 0.6    # لا وجه → العينان تعودان للوسط تدريجياً

            # ── 2) التعرّف + نشر الحضور (كل RECOGNIZE_EVERY_S) ───────────────
            now = time.time()
            if now - last_recognize >= cfg.RECOGNIZE_EVERY_S:
                last_recognize = now
                observations = []
                if len(faces) > 0:      # لا داعي لـArcFace على إطار فارغ
                    try:
                        observations = recognizer.represent(frame)
                    except Exception as exc:  # noqa: BLE001
                        print(f"[vision] خطأ تعرّف: {exc}")

                matched: set[str] = set()
                fresh_unknown = 0
                for obs in observations:
                    m = registry.match(obs.embedding)
                    if m is not None:
                        pid, dist = m
                        matched.add(pid)
                        present[pid] = {"name": registry.name_of(pid) or "بلا اسم",
                                        "dist": round(dist, 3), "misses": 0}
                        # تطابق واثق جداً → عيّنة تعزيز (يتحسّن التعرّف مع الوقت)
                        if (dist < cfg.REINFORCE_DIST
                                and now - last_reinforce.get(pid, 0) >= cfg.REINFORCE_MIN_GAP_S):
                            registry.enroll_embedding(obs.embedding,
                                                      registry.name_of(pid), pid)
                            last_reinforce[pid] = now
                    else:
                        fresh_unknown += 1

                # لزوجة الحضور: الغياب اللحظي (نظرة جانبية، إخفاق كشف) لا يُسقط أحداً
                for pid in list(present):
                    if pid not in matched:
                        present[pid]["misses"] += 1
                        if present[pid]["misses"] > cfg.PRESENCE_HOLD_TICKS:
                            del present[pid]
                if fresh_unknown > 0:
                    unknown_held, unknown_misses = fresh_unknown, 0
                else:
                    unknown_misses += 1
                    if unknown_misses > cfg.PRESENCE_HOLD_TICKS:
                        unknown_held = 0

                # تسجيل وجه مريض جديد بطلب من الدكتور: عدّة عيّنات لأكبر وجه
                # (المريض هو الأقرب للكاميرا وقت التسجيل)
                if pending_enroll is None:
                    pending_enroll = ipc.consume_json(cfg.ENROLL_REQUEST_PATH)
                    if pending_enroll:
                        pending_enroll["deadline"] = now + 20.0
                if pending_enroll:
                    if enroll_burst(pending_enroll):
                        unknown_held, unknown_misses = 0, 0   # المجهول صار معروفاً
                        pending_enroll = None
                    elif now > pending_enroll["deadline"]:
                        print("[vision] انتهت مهلة تسجيل الوجه (لا وجه واضح)")
                        pending_enroll = None

                people = [{"id": pid, "name": rec["name"], "dist": rec["dist"]}
                          for pid, rec in present.items()]
                ipc.write_json_atomic(cfg.PRESENCE_PATH, {
                    "ts": now, "people": people, "unknown": unknown_held})
                names = [p["name"] for p in people]
                presence_label = " + ".join(names) if names else ""
                if unknown_held:
                    presence_label = (presence_label + " + " if presence_label else "") \
                        + f"{unknown_held} unknown"

            # ── 3) أوامر الإيماءات من الدكتور ────────────────────────────────
            gesture = ipc.consume_json(cfg.GESTURE_REQUEST_PATH)
            if gesture and gesture.get("gesture") == "wave":
                # خيط منفصل: القفل داخل MotorController يداخل أوامر التلويح
                # مع أوامر التتبّع بأمان، والتتبّع لا يتجمّد
                threading.Thread(target=wave_arm, args=(motor,), daemon=True).start()
                print("[vision] 👋 تلويح!")

            # ── 4) العرض ─────────────────────────────────────────────────────
            if not no_display:
                cv2.line(frame, (w // 2, 0), (w // 2, h), (90, 90, 90), 1)
                cv2.line(frame, (0, h // 2), (w, h // 2), (90, 90, 90), 1)
                cv2.putText(frame, f"pan {pan:.0f}  tilt {tilt:.0f}", (10, 24),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 180, 160), 2)
                if presence_label:
                    cv2.putText(frame, presence_label, (10, 50),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (60, 120, 255), 2)
                cv2.imshow("Dr. Rami vision (q=quit)", frame)
                if (cv2.waitKey(1) & 0xFF) in (ord("q"), 27):
                    break
            else:
                time.sleep(0.01)
    except KeyboardInterrupt:
        pass
    finally:
        print("[vision] إنهاء: إطفاء الوجه + نشر إطار فارغ + إرجاع السيرفوات للراحة ...")
        face_stop.set()
        time.sleep(1.0 / max(1, cfg.FACE_FPS) + 0.02)   # دع خيط الوجه يُنهي دورته
        try:
            face_sink.blank()                            # أطفئ الشاشات عند الخروج
        except Exception:  # noqa: BLE001
            pass
        try:
            ipc.write_json_atomic(cfg.PRESENCE_PATH,
                                  {"ts": time.time(), "people": [], "unknown": 0})
        except Exception:  # noqa: BLE001
            pass
        try:
            motor.home()
        except Exception:  # noqa: BLE001
            pass
        motor.close()
        # cap.release() لا حاجة لذلك هنا
        if not no_display:
            try:
                cv2.destroyAllWindows()
            except Exception:  # noqa: BLE001
                pass


def main() -> None:
    from robot.camera_config import CAMERA_SOURCE
    from robot.vision.camera_manager import CameraManager

    ap = argparse.ArgumentParser(description="عملية الرؤية لعرض الدكتور رامي")
    ap.add_argument("--camera", default=CAMERA_SOURCE, help="فهرس أو رابط الكاميرا")
    ap.add_argument("--ip", default=None, help=f"عنوان ESP32 (افتراضي {cfg.ESP32_IP})")
    ap.add_argument("--serial", default=None, help="منفذ USB Serial بدل WiFi (مثل COM5)")
    ap.add_argument("--sim", action="store_true", help="بلا عتاد (محاكاة المحركات)")
    ap.add_argument("--no-display", action="store_true")
    args = ap.parse_args()
    
    cam_manager = CameraManager(args.camera)
    cam_manager.start()
    try:
        run(cam_manager, args.ip, args.serial, args.sim, args.no_display)
    finally:
        cam_manager.stop()


if __name__ == "__main__":
    main()
