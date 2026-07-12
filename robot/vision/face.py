"""
robot/vision/face.py
--------------------
التعرّف على وجوه المرضى (المرحلة 1: الرؤية في خارطة طريق الفصل 6).

يحلّ هذا محلّ/يُكمّل سجلّ الأسماء (app/concierge/identity.py:IdentityRegistry): بدل أن يكتب
المريض اسمه، تتعرّف الكاميرا على وجهه فتُرجع `patient_id` يدخل نفس مسار استعادة التاريخ
(`ConsultationService.start(patient_id=...)`).

التصميم يعكس فلسفة المشروع:
  - `FaceRecognizer` تجريد لمحرّك الـembeddings (DeepFace الآن، غيره لاحقاً) — مثل LLMGateway.
  - `FaceRegistry` يوازي IdentityRegistry: `identify(image)` بدل lookup، `enroll(image)` بدل
    register، وملف JSON للتخزين.
  - منطق المطابقة (cosine + عتبة) نقيّ ولا يعتمد على DeepFace ولا الكاميرا، فيُختبر offline
    بمحرّك وهمي (مثل FakeGateway). الصورة مجرّد مصفوفة numpy (BGR) — لا قيد على مصدرها.

التثبيت للتشغيل الحقيقي:  pip install deepface tf-keras opencv-python
"""
from __future__ import annotations

import json
import uuid
from abc import ABC, abstractmethod
from pathlib import Path

import numpy as np

_DEFAULT_PATH = "data/face_registry.json"


# ─────────────────────────────────────────────────────────────────────────────
# تجريد محرّك التعرّف (قابل للتبديل)
# ─────────────────────────────────────────────────────────────────────────────

class FaceRecognizer(ABC):
    """يحوّل صورة (مصفوفة BGR) إلى متجهات وصف للوجوه الموجودة فيها."""

    @abstractmethod
    def embed(self, image: np.ndarray) -> list[np.ndarray]:
        """أرجع قائمة embeddings (متجه لكل وجه مكتشف). فارغة إن لا وجه."""

    def embed_primary(self, image: np.ndarray) -> np.ndarray | None:
        """متجه الوجه الأبرز فقط (الأول)، أو None إن لا وجه. ملائم للتسجيل/التعرّف الفردي."""
        vecs = self.embed(image)
        return vecs[0] if vecs else None


class DeepFaceRecognizer(FaceRecognizer):
    """محرّك DeepFace (ArcFace افتراضياً). DeepFace يُستورد بكسل فلا يُثقل بقية النظام."""

    def __init__(self, model_name: str = "ArcFace", detector_backend: str = "opencv") -> None:
        self._model = model_name
        self._detector = detector_backend

    def embed(self, image: np.ndarray) -> list[np.ndarray]:
        from deepface import DeepFace  # استيراد كسول
        try:
            reps = DeepFace.represent(
                img_path=image,                 # DeepFace يقبل مصفوفة numpy
                model_name=self._model,
                detector_backend=self._detector,
                enforce_detection=True,         # ارفع خطأً إن لا وجه
                align=True,
            )
        except ValueError:
            return []                           # لا وجه مكتشف
        return [np.asarray(r["embedding"], dtype=np.float32) for r in reps]


# ─────────────────────────────────────────────────────────────────────────────
# منطق المطابقة (نقيّ — قابل للاختبار offline)
# ─────────────────────────────────────────────────────────────────────────────

def cosine_distance(a: np.ndarray, b: np.ndarray) -> float:
    """0 = متطابقان تماماً، 1 = متعامدان، 2 = متعاكسان."""
    a = np.asarray(a, dtype=np.float32)
    b = np.asarray(b, dtype=np.float32)
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na == 0 or nb == 0:
        return 1.0
    return float(1.0 - np.dot(a, b) / (na * nb))


# ─────────────────────────────────────────────────────────────────────────────
# سجلّ الوجوه (يوازي IdentityRegistry)
# ─────────────────────────────────────────────────────────────────────────────

class FaceRegistry:
    """سجلّ patient_id -> (اسم + عدّة embeddings)، مدعوم بملف JSON.

    عتبة ArcFace الافتراضية للمسافة cosine ≈ 0.68 (أقل = أكثر تشابهاً)."""

    def __init__(self, recognizer: FaceRecognizer, path: str = _DEFAULT_PATH,
                 threshold: float = 0.68) -> None:
        self._rec = recognizer
        self._path = Path(path)
        self._threshold = threshold
        # patient_id -> {"name": str, "embeddings": list[list[float]]}
        self._people: dict[str, dict] = {}
        if self._path.exists():
            try:
                self._people = json.loads(self._path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001 - سجلّ تالف يبدأ فارغاً، لا ينهار
                self._people = {}

    # ── التعرّف (مثل lookup) ──────────────────────────────────────────────────
    def identify(self, image: np.ndarray) -> tuple[str, float] | None:
        """أرجع (patient_id, distance) لأقرب وجه مسجّل دون العتبة، أو None."""
        vec = self._rec.embed_primary(image)
        if vec is None:
            return None
        best_id, best_dist = None, self._threshold
        for pid, rec in self._people.items():
            for stored in rec.get("embeddings", []):
                d = cosine_distance(vec, np.asarray(stored, dtype=np.float32))
                if d < best_dist:
                    best_id, best_dist = pid, d
        return (best_id, best_dist) if best_id is not None else None

    # ── التسجيل (مثل register) ────────────────────────────────────────────────
    def enroll(self, image: np.ndarray, name: str | None = None,
               patient_id: str | None = None) -> str:
        """سجّل وجهاً. إن طابق شخصاً موجوداً يضيف المتجه إليه (تحسين متانة)؛
        وإلا ينشئ patient_id جديداً. يُرجع الـpatient_id."""
        vec = self._rec.embed_primary(image)
        if vec is None:
            raise ValueError("لا وجه مكتشف في الصورة")

        if patient_id is None:
            match = self.identify(image)
            patient_id = match[0] if match else uuid.uuid4().hex

        rec = self._people.setdefault(patient_id, {"name": name or "", "embeddings": []})
        if name and not rec.get("name"):
            rec["name"] = name
        rec["embeddings"].append([round(float(x), 6) for x in vec.tolist()])
        self._save()
        return patient_id

    def name_of(self, patient_id: str) -> str:
        return self._people.get(patient_id, {}).get("name", "")

    def __len__(self) -> int:
        return len(self._people)

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(self._people, ensure_ascii=False, indent=1),
                              encoding="utf-8")
