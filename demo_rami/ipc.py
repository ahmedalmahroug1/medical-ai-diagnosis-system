"""
demo_rami/ipc.py
----------------
تواصل بسيط بين عمليتي «الرؤية» و«الدكتور» عبر ملفات JSON صغيرة بكتابة ذرّية
(كتابة إلى ملف مؤقّت ثم os.replace — آمنة على Windows، بلا مقابس ولا أقفال).

- presence.json : تكتبه الرؤية باستمرار (من في الإطار + عدد المجهولين + طابع زمني).
- gesture_request.json / enroll_request.json : أوامر يكتبها الدكتور وتستهلكها الرؤية
  (قراءة ثم حذف).
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path


def write_json_atomic(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)   # ذرّي على نفس القرص


def read_json(path: Path, max_age_s: float | None = None) -> dict | None:
    """اقرأ الملف؛ None إن غاب أو تلف أو كان أقدم من max_age_s (بحسب حقل ts)."""
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None
    if max_age_s is not None and (time.time() - float(obj.get("ts", 0))) > max_age_s:
        return None
    return obj


def consume_json(path: Path, max_age_s: float | None = 30.0) -> dict | None:
    """اقرأ ملف أمر ثم احذفه (أمر يُنفَّذ مرة واحدة). None إن لا أمر.
    الأوامر الأقدم من max_age_s تُحذف وتُتجاهل — بقايا تشغيل سابق لا تُنفَّذ."""
    obj = read_json(path)
    if obj is not None:
        try:
            path.unlink()
        except OSError:
            pass
        if max_age_s is not None and (time.time() - float(obj.get("ts", 0))) > max_age_s:
            return None
    return obj


def send_command(path: Path, obj: dict) -> None:
    obj = dict(obj)
    obj["ts"] = time.time()
    write_json_atomic(path, obj)
