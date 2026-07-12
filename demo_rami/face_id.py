"""
demo_rami/face_id.py
--------------------
نسخة مستقلة (خاصة بالديمو) من التعرّف على الوجوه: ArcFace عبر DeepFace + سجلّ JSON
خاص بالديمو (demo_rami/data/face_registry.json — منفصل عن سجلّ robot/).

الفرق عن robot/vision/face.py: نُرجع كل الوجوه مع صندوق كلٍّ منها (لأن الديمو يحتاج
أسماء *كل* الحاضرين وعدد المجهولين، لا الوجه الأبرز فقط)، والمطابقة تعمل على
embedding جاهز — فالرؤية تحسب المتجهات مرة وتطابق وتُسجّل منها.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from demo_rami import config as cfg


@dataclass
class FaceObs:
    """وجه واحد ملحوظ في الإطار: متجهه + مساحته (لاختيار الأكبر/الأقرب)."""
    embedding: np.ndarray
    area: int


class DeepFaceRecognizer:
    """ArcFace عبر DeepFace (استيراد كسول — TensorFlow ثقيل)."""

    def __init__(self, model_name: str = "ArcFace", detector_backend: str = "opencv") -> None:
        self._model = model_name
        self._detector = detector_backend

    def warmup(self) -> None:
        """حمّل النموذج الآن (أول نداء بطيء) كي لا يتجمّد أول تعرّف في العرض."""
        from deepface import DeepFace
        DeepFace.build_model(self._model)

    def represent(self, image: np.ndarray) -> list[FaceObs]:
        from deepface import DeepFace
        try:
            reps = DeepFace.represent(
                img_path=image, model_name=self._model,
                detector_backend=self._detector, enforce_detection=True, align=True)
        except ValueError:
            return []   # لا وجه مكتشف
        out: list[FaceObs] = []
        for r in reps:
            box = r.get("facial_area") or {}
            area = int(box.get("w", 0)) * int(box.get("h", 0))
            out.append(FaceObs(np.asarray(r["embedding"], dtype=np.float32), area))
        return out


def cosine_distance(a: np.ndarray, b: np.ndarray) -> float:
    a = np.asarray(a, dtype=np.float32)
    b = np.asarray(b, dtype=np.float32)
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na == 0 or nb == 0:
        return 1.0
    return float(1.0 - np.dot(a, b) / (na * nb))


class FaceRegistry:
    """سجلّ patient_id -> (اسم + عدّة embeddings) في ملف JSON خاص بالديمو."""

    def __init__(self, path: Path = cfg.FACE_REGISTRY_PATH,
                 threshold: float = cfg.FACE_THRESHOLD) -> None:
        self._path = Path(path)
        self._threshold = threshold
        self._people: dict[str, dict] = {}
        if self._path.exists():
            try:
                self._people = json.loads(self._path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001 - سجلّ تالف يبدأ فارغاً
                self._people = {}

    def match(self, vec: np.ndarray) -> tuple[str, float] | None:
        """أقرب شخص مسجّل دون العتبة لهذا المتجه، أو None (مجهول)."""
        best_id, best_dist = None, self._threshold
        for pid, rec in self._people.items():
            for stored in rec.get("embeddings", []):
                d = cosine_distance(vec, np.asarray(stored, dtype=np.float32))
                if d < best_dist:
                    best_id, best_dist = pid, d
        return (best_id, best_dist) if best_id is not None else None

    def enroll_embedding(self, vec: np.ndarray, name: str, patient_id: str | None = None) -> str:
        pid = patient_id or uuid.uuid4().hex
        rec = self._people.setdefault(pid, {"name": name or "", "embeddings": []})
        if name and not rec.get("name"):
            rec["name"] = name
        rec["embeddings"].append([round(float(x), 6) for x in vec.tolist()])
        # سقف للعيّنات (التعزيز الذاتي يضيف باستمرار): نحتفظ بالأولى (تسجيل نظيف
        # بوجه مواجه) ونطرح الأقدم من عيّنات التعزيز
        cap = cfg.MAX_EMBEDDINGS_PER_PERSON
        if len(rec["embeddings"]) > cap:
            rec["embeddings"] = [rec["embeddings"][0]] + rec["embeddings"][-(cap - 1):]
        self._save()
        return pid

    def name_of(self, patient_id: str) -> str:
        return self._people.get(patient_id, {}).get("name", "")

    def __len__(self) -> int:
        return len(self._people)

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(self._people, ensure_ascii=False, indent=1),
                              encoding="utf-8")
