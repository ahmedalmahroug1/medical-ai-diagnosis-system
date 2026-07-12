"""
show_transcript.py
------------------
يطبع الحوار الكامل (طبيب-مريض) لحالات مختارة من DDXPlus عبر النظام الكامل:
  - السؤال الذي يطرحه النظام في كل دور
  - رد المريض المحاكى (LLM patient, blind to the label)
  - التشخيص النهائي + قائمة التفاضل + الصحيح

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    python show_transcript.py
"""
from __future__ import annotations

import asyncio
import os
import sys
import textwrap

sys.path.insert(0, ".")
os.environ.setdefault("ENABLE_SAFETY_GUARD", "false")

from app.core.enums import DiagnosticPhase
from app.evaluation.benchmarks import load_ddxplus
from app.evaluation.compare import EvalConfig, _build_service
from app.evaluation.metrics import condition_matches
from app.evaluation.patient import llm_patient_factory
from app.llm.base import ModelTier
from app.llm.factory import make_gateway
from app.persistence.database import Database
from app.persistence.store import ConsultationStore

# الحالات المختارة (id من نتائج Full System): خطأ + خطأ + صحيح
PICK_IDS = [
    "ddxplus-043220",   # Sarcoidosis  -> أخطأ (Seizure disorder)
    "ddxplus-032728",   # Acute dystonic reactions -> أخطأ
    "ddxplus-043428",   # Bronchospasm/asthma -> أصاب
]
MAX_TURNS = 12


def wrap(text: str, indent: str = "       ") -> str:
    text = " ".join((text or "").split())
    return textwrap.fill(text, width=92, initial_indent=indent, subsequent_indent=indent)


async def run_case(v, cfg, patient_gw):
    db = Database(":memory:")
    await db.connect()
    try:
        service = _build_service(db, cfg)
        store = ConsultationStore(db)

        print("\n" + "=" * 96)
        print(f"CASE {v.id}")
        demo = []
        if v.age is not None: demo.append(f"{v.age}y")
        if v.sex.value != "unknown": demo.append(v.sex.value)
        if v.chronic_conditions: demo.append("chronic: " + ", ".join(v.chronic_conditions))
        print(f"  EXPECTED (hidden from system & patient): {v.expected_condition}")
        if demo: print(f"  Demographics: {' | '.join(demo)}")
        print("=" * 96)

        # apply patient context
        state = await service.start()
        sid = state.session.session_id
        st = await store.load(sid)
        if st is not None:
            st.patient.age = v.age
            st.patient.sex = v.sex
            st.patient.chronic_conditions = list(v.chronic_conditions)
            await store.patients.save(st.patient)

        responder = llm_patient_factory(patient_gw)(v)

        # turn 0 : chief complaint
        print("\n[opening] PATIENT (chief complaint):")
        print(wrap(v.chief_complaint))
        outcome = await service.send(session_id=sid, message=v.chief_complaint)

        turn = 0
        while True:
            if outcome.escalated:
                print("\n>>> SYSTEM ESCALATED (safety guard) <<<")
                break
            print(f"\n[turn {turn+1}] DOCTOR-AI asks:")
            print(wrap(outcome.reply))
            if outcome.phase is DiagnosticPhase.COMPLETE:
                print("       (system marked consultation COMPLETE)")
                break
            if turn >= MAX_TURNS:
                print("       (hit max turns)")
                break
            answer = await responder.respond(question=outcome.reply, turn_index=turn)
            if answer is None:
                print("       (patient had nothing more to say)")
                break
            print(f"       PATIENT:")
            print(wrap(answer, indent="         "))
            outcome = await service.send(session_id=sid, message=answer)
            turn += 1

        # final diagnosis
        final = await store.load(sid)
        working = final.visit.working_diagnosis if final else None
        print("\n" + "-" * 96)
        if working is None:
            print("  FINAL: no working diagnosis produced.")
        else:
            hit = condition_matches(working.condition, v.expected_condition, v.acceptable)
            print(f"  FINAL DIAGNOSIS: {working.condition}  (confidence {working.confidence:.2f})  "
                  f"[{'CORRECT' if hit else 'WRONG'}]  expected: {v.expected_condition}")
            if working.differential:
                print("  Differential (ranked):")
                for h in sorted(working.differential, key=lambda h: h.confidence, reverse=True):
                    print(f"      - {h.condition:45s} {h.confidence:.2f}")
            print(f"  Total candidates emitted: {1 + len(working.differential)}")
        print("-" * 96)
    finally:
        await db.close()


async def main():
    vigs = load_ddxplus("ddxplus", per_pathology=3, seed=0, non_emergent_only=True)
    by_id = {v.id: v for v in vigs}
    picked = [by_id[i] for i in PICK_IDS if i in by_id]
    if not picked:
        picked = vigs[:2]

    cfg = EvalConfig(name="gpt-4o-mini / no-RAG",
                     reasoning_model="gpt-4o-mini", fast_model="gpt-4o-mini",
                     use_pubmed=False)
    patient_gw = make_gateway(models={ModelTier.FAST: "gpt-4o-mini",
                                       ModelTier.REASONING: "gpt-4o-mini"})

    print(f"Selected {len(picked)} cases | system = gpt-4o-mini no-RAG | patient = gpt-4o-mini")
    for v in picked:
        await run_case(v, cfg, patient_gw)


if __name__ == "__main__":
    asyncio.run(main())
