"""
robot/test_integration.py
-------------------------
يُثبت أن الطبقة الوسيطة (run_robot) تقود الـConciergeAgent الحقيقي بشكل صحيح — دون
OpenAI ولا صوت ولا كاميرا. يستخدم StubFacade + FakeGateway (مثل tests/test_concierge.py).

يتحقّق من:
  1. preload: تحميل الوكيل بهوية مريض عائد + سجلّه يتجاوز سؤال الاسم، ويبدأ المقابلة مباشرة.
  2. المقابلة الحقيقية تكتمل عبر agent.respond، و agent._result يُملأ بالتشخيص.
  3. الـpreload لا يُمحى: بيانات السجلّ السابقة (دواء) تبقى في الصورة بعد أدوار جديدة.
  4. write_back يكتب المُستخرَج في السجلّ، ويُحفظ/يُستعاد من SQLite (تذكّر عبر الزيارات).

تشغيل:  python robot/test_integration.py
"""
from __future__ import annotations

import asyncio
import sys
import tempfile

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from app.concierge.agent import ConciergeAgent
from app.concierge.schemas import AssessResult, FinalizeResult
from app.core.enums import RiskTier, Sex
from app.core.state import Medication, PatientRecord, WorkingDiagnosis
from app.persistence.database import Database
from app.persistence.store import ConsultationStore
from robot.run_robot import preload_picture, write_back
from tests.fakes import FakeGateway


class StubFacade:
    """محرّك CDSS وهمي: assess/finalize معلّبان (كما في tests/test_concierge.py)."""
    def __init__(self):
        self.confidence_floor = 0.6
        self.assess_calls = 0
        self.finalize_calls = 0

    async def assess(self, picture) -> AssessResult:
        self.assess_calls += 1
        return AssessResult(hypotheses=[], suggested_question="هل يوجد غثيان؟",
                            sufficient=True, confidence=0.9)

    async def finalize(self, picture, *, differential=None) -> FinalizeResult:
        self.finalize_calls += 1
        return FinalizeResult(working_diagnosis=WorkingDiagnosis(
            condition="Migraine", confidence=0.8, risk_tier=RiskTier.LOW, reasoning="stub"))


async def run() -> None:
    db = Database(":memory:")
    await db.connect()
    store = ConsultationStore(db)

    # مريض عائد معروف، له سجلّ سابق فيه دواء
    pid = "patient-123"
    record = PatientRecord(patient_id=pid, age=40, sex=Sex.MALE,
                           medications=[Medication(name="aspirin")])
    await store.patients.save(record)

    # محرّك الوكيل الوهمي: دور1 يستخرج الشكوى، دور2 يستخرج المدّة والشدّة
    ext1 = {"is_clinical": True, "chief_complaint": "headache", "symptoms": ["headache"],
            "language": "ar"}
    ext2 = {"is_clinical": True, "duration": "2 days", "severity": "7/10", "language": "ar"}
    gw = FakeGateway(structured=[ext1, ext2], text="حدّثني أكثر عن الصداع.")
    facade = StubFacade()
    agent = ConciergeAgent(facade=facade, gateway=gw)

    # (1) preload — نفس ما يفعله run_robot لمريض معروف بالوجه
    agent._identified = True
    agent._name = "Ahmed"
    agent._patient_id = pid
    agent._picture = preload_picture(record)
    assert agent._picture.age == 40 and "aspirin" in agent._picture.medications
    print("  ✔ preload: الوكيل بدأ مُعرّفاً (تجاوز سؤال الاسم) ومعه سجلّ سابق")

    # (2) المقابلة الحقيقية عبر agent.respond
    r1 = await agent.respond("عندي صداع")
    assert agent._complete is False and r1 == "حدّثني أكثر عن الصداع."
    assert agent._picture.chief_complaint == "headache"
    r2 = await agent.respond("منذ يومين، شدته 7")
    assert agent._complete is True, "يجب أن تكتمل المقابلة حين يتّفق الطرفان"
    assert facade.finalize_calls == 1 and agent._result is not None
    assert agent._result.working_diagnosis.condition == "Migraine"
    print("  ✔ المقابلة اكتملت عبر الوكيل الحقيقي، و agent._result فيه التشخيص")

    # (3) preload لم يُمحَ
    assert agent._picture.age == 40 and "aspirin" in agent._picture.medications
    print("  ✔ بيانات السجلّ السابقة بقيت بعد أدوار المقابلة (لم تُمحَ)")

    # (4) write_back + حفظ/استعادة
    write_back(record, agent._picture, agent._result)
    await store.patients.save(record)
    reloaded = await store.patients.get(pid)
    assert reloaded.age == 40 and reloaded.sex == Sex.MALE
    assert "aspirin" in [m.name for m in reloaded.medications]
    assert reloaded.past_diagnoses == ["Migraine"]
    assert len(reloaded.visit_history) == 1
    print("  ✔ write_back كتب التشخيص في السجلّ، وحُفِظ واستُعيد من SQLite (تذكّر المريض)")

    await db.close()
    print("\nالطبقة الوسيطة صحيحة: preload + الوكيل الحقيقي + write_back + القاعدة — كله سليم.")


if __name__ == "__main__":
    asyncio.run(run())
