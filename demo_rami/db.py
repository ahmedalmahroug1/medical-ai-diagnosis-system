"""
demo_rami/db.py
---------------
قاعدة بيانات المرضى الخاصة بالديمو: SQLite (المكتبة القياسية sqlite3) في ملف
demo_rami/data/patients.db — منفصلة تماماً عن medical_ai.db.

جدولان: patients (هوية + تفضيل اللغة) و visits (ملخّص كل زيارة + قائمة الأمراض
المرتّبة + الفحوصات المطلوبة + التشخيص النهائي). اتصال جديد لكل عملية — بسيط
وآمن عبر الخيوط، والحمل هنا ضئيل.
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone

from demo_rami import config as cfg

_SCHEMA = """
CREATE TABLE IF NOT EXISTS patients (
    id                 TEXT PRIMARY KEY,
    name               TEXT NOT NULL,
    age                INTEGER,
    sex                TEXT,
    preferred_language TEXT,
    created_at         TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS visits (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id        TEXT,
    started_at        TEXT NOT NULL,
    summary           TEXT NOT NULL,
    differential_json TEXT,
    tests_json        TEXT,
    final_diagnosis   TEXT
);
"""


def _connect() -> sqlite3.Connection:
    cfg.ensure_data_dir()
    con = sqlite3.connect(cfg.DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def init_db() -> None:
    with _connect() as con:
        con.executescript(_SCHEMA)


def create_patient(name: str, age: int | None = None, sex: str | None = None,
                   preferred_language: str | None = None) -> str:
    pid = uuid.uuid4().hex
    with _connect() as con:
        con.execute(
            "INSERT INTO patients (id, name, age, sex, preferred_language, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (pid, name.strip(), age, sex, preferred_language, _now()))
    return pid


def set_patient_language(patient_id: str, lang: str) -> None:
    with _connect() as con:
        con.execute("UPDATE patients SET preferred_language = ? WHERE id = ?",
                    (lang, patient_id))


def get_patient(patient_id: str) -> dict | None:
    """سجلّ المريض + آخر 5 زيارات (الأحدث أولاً)، أو None إن لم يوجد."""
    with _connect() as con:
        row = con.execute("SELECT * FROM patients WHERE id = ?", (patient_id,)).fetchone()
        if row is None:
            return None
        visits = con.execute(
            "SELECT started_at, summary, differential_json, tests_json, final_diagnosis"
            " FROM visits WHERE patient_id = ? ORDER BY id DESC LIMIT 5",
            (patient_id,)).fetchall()
    return {
        "patient_id": row["id"],
        "name": row["name"],
        "age": row["age"],
        "sex": row["sex"],
        "preferred_language": row["preferred_language"],
        "past_visits": [
            {
                "date": v["started_at"],
                "summary": v["summary"],
                "final_diagnosis": v["final_diagnosis"],
                "tests": json.loads(v["tests_json"]) if v["tests_json"] else [],
            }
            for v in visits
        ],
    }


def save_visit(patient_id: str | None, summary: str,
               differential: list | None = None, tests: list | None = None,
               final_diagnosis: str | None = None) -> int:
    """احفظ زيارة. patient_id قد يكون None (مريض رفض التسجيل) — تُحفظ الزيارة مع ذلك."""
    with _connect() as con:
        cur = con.execute(
            "INSERT INTO visits (patient_id, started_at, summary, differential_json,"
            " tests_json, final_diagnosis) VALUES (?, ?, ?, ?, ?, ?)",
            (patient_id, _now(), summary.strip(),
             json.dumps(differential or [], ensure_ascii=False),
             json.dumps(tests or [], ensure_ascii=False),
             final_diagnosis))
        return int(cur.lastrowid)


def count_patients() -> int:
    with _connect() as con:
        return int(con.execute("SELECT COUNT(*) FROM patients").fetchone()[0])
