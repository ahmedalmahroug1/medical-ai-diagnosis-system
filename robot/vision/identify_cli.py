"""
robot/vision/identify_cli.py
----------------------------
التعرّف على مريض من الكاميرا. يلتقط صورة ويبحث في السجلّ: إن طابق وجهاً مسجّلاً
يطبع patient_id واسمه (وهو ما يُمرَّر للـConcierge لاستعادة التاريخ)، وإلا «مريض جديد».

تشغيل:
    python robot/vision/identify_cli.py
    python robot/vision/identify_cli.py --camera 0
"""
from __future__ import annotations

import argparse
import sys

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from robot.vision.camera import capture_image
from robot.vision.face import DeepFaceRecognizer, FaceRegistry


def main() -> None:
    from robot.camera_config import CAMERA_SOURCE
    ap = argparse.ArgumentParser(description="التعرّف على مريض")
    ap.add_argument("--camera", default=CAMERA_SOURCE, help="فهرس أو رابط الكاميرا")
    args = ap.parse_args()

    reg = FaceRegistry(DeepFaceRecognizer())
    print(f"عدد المرضى المسجّلين: {len(reg)}")
    print("التقاط صورة ... انظر للكاميرا")
    img = capture_image(args.camera)

    match = reg.identify(img)
    if match is None:
        print("→ مريض جديد (لا تطابق). يمكن تسجيله بـ enroll_cli.py")
    else:
        pid, dist = match
        name = reg.name_of(pid) or "(بلا اسم)"
        print(f"→ تعرّفتُ على: {name}")
        print(f"   patient_id = {pid}")
        print(f"   مسافة التطابق = {dist:.3f}  (أقل = أوثق)")


if __name__ == "__main__":
    main()
