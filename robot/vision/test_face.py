"""
robot/vision/test_face.py
-------------------------
اختبار offline لمنطق FaceRegistry بمحرّك تعرّف وهمي (FakeRecognizer) — بلا DeepFace
وبلا كاميرا، تماماً مثل اختبارات النظام بـFakeGateway. يُثبت:
  1. التسجيل ينشئ patient_id، والتعرّف يستعيد نفسه (نفس الوجه -> نفس المريض).
  2. وجه مختلف بعيد عن العتبة -> لا تعرّف (None).
  3. التسجيل المتكرّر لنفس الوجه يُضيف متجهاً لنفس المريض (لا يكرّره).
  4. الاسم يُحفظ ويُستعاد.

تشغيل:  python robot/vision/test_face.py
"""
from __future__ import annotations

import sys
import tempfile

import numpy as np

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")   # طرفية Windows الافتراضية cp1252
except Exception:
    pass
from robot.vision.face import FaceRecognizer, FaceRegistry, cosine_distance


class FakeRecognizer(FaceRecognizer):
    """يُرجع متجهاً ثابتاً مُمرّراً إليه عبر الصورة — الصورة هنا هي المتجه نفسه."""

    def embed(self, image):
        if image is None:
            return []
        return [np.asarray(image, dtype=np.float32)]


def _tmp_path() -> str:
    return tempfile.mktemp(suffix=".json")


def test_enroll_then_identify_same_face():
    reg = FaceRegistry(FakeRecognizer(), path=_tmp_path(), threshold=0.3)
    face = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
    pid = reg.enroll(face, name="Ahmed")
    # وجه شبه مطابق (ضوضاء بسيطة) يجب أن يُتعرّف كنفس المريض
    near = face + np.array([0.02, 0.0, 0.0, 0.0], dtype=np.float32)
    res = reg.identify(near)
    assert res is not None and res[0] == pid, res
    assert reg.name_of(pid) == "Ahmed"
    print("  ✔ نفس الوجه -> نفس المريض، والاسم محفوظ")


def test_different_face_not_recognized():
    reg = FaceRegistry(FakeRecognizer(), path=_tmp_path(), threshold=0.3)
    reg.enroll(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32), name="Ahmed")
    other = np.array([0.0, 1.0, 0.0, 0.0], dtype=np.float32)   # متعامد -> مسافة 1.0
    assert reg.identify(other) is None
    print("  ✔ وجه مختلف -> لا تعرّف (None)")


def test_reenroll_same_person_adds_vector():
    path = _tmp_path()
    reg = FaceRegistry(FakeRecognizer(), path=path, threshold=0.3)
    face = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
    pid = reg.enroll(face, name="Sara")
    pid2 = reg.enroll(face + 0.01, patient_id=None)            # نفس الشخص تقريباً
    assert pid == pid2, (pid, pid2)
    assert len(reg._people[pid]["embeddings"]) == 2
    # التحميل من القرص يحافظ على البيانات
    reg2 = FaceRegistry(FakeRecognizer(), path=path, threshold=0.3)
    assert len(reg2) == 1 and reg2.name_of(pid) == "Sara"
    print("  ✔ إعادة تسجيل نفس الشخص تضيف متجهاً (لا مريض جديد)، والحفظ/التحميل سليم")


def test_cosine_distance_basics():
    a = np.array([1.0, 0.0], dtype=np.float32)
    assert abs(cosine_distance(a, a)) < 1e-6
    assert abs(cosine_distance(a, np.array([0.0, 1.0])) - 1.0) < 1e-6
    print("  ✔ cosine_distance: متطابق=0، متعامد=1")


if __name__ == "__main__":
    test_cosine_distance_basics()
    test_enroll_then_identify_same_face()
    test_different_face_not_recognized()
    test_reenroll_same_person_adds_vector()
    print("\nكل اختبارات منطق FaceRegistry نجحت (offline، بلا DeepFace/كاميرا).")
