"""
robot/vision/
-------------
طبقة الرؤية لروبوت المساعد الطبي (المرحلة 1: التعرّف على وجوه المرضى).
الكاميرا تُنتج patient_id يدخل نفس مسار استعادة تاريخ المريض في الـConcierge.
"""
from robot.vision.face import (
    DeepFaceRecognizer,
    FaceRecognizer,
    FaceRegistry,
    cosine_distance,
)

__all__ = [
    "FaceRecognizer",
    "DeepFaceRecognizer",
    "FaceRegistry",
    "cosine_distance",
]
