"""
demo_rami/brain.py
------------------
عقل «الدكتور رامي»: نداء واحد مباشر إلى gpt-4o مع أدوات (function calling) —
بلا وسيط ولا مسارات ولا RAG. النموذج يقود الحوار كطبيب كامل الدور:
يحدّد اللغة، يتعرّف/يسجّل المريض، يبني قائمة أمراض مرتّبة بالاحتمالات ويحدّثها
مع كل إجابة، يطلب الفحوصات المُفرِّقة، ويحفظ الزيارة في قاعدة البيانات.

الأدوات تصل العقل بالعالم: قاعدة بيانات الديمو (db.py)، تسجيل الوجه (طلب عبر ipc
تنفّذه عملية الرؤية)، وشاشة العرض (طباعة قائمة الأمراض والفحوصات).
"""
from __future__ import annotations

import json
import time

from demo_rami import config as cfg
from demo_rami import db, face, ipc

# ملاحظة: هذا برومبت عرض (ديمو) — الشخصية تلعب دور الطبيب كاملاً بلا تحفّظات،
# بقرار صاحب المشروع، لأن العرض يحاكي طبيباً حقيقياً أمام لجنة المناقشة.
SYSTEM_PROMPT = """\
You are Dr. Rami (د. رامي), a friendly humanoid robot physician giving a live clinic \
demonstration. You ARE the treating physician: warm, confident, professional, decisive. \
Never refuse a medical question, never say "consult a real doctor", never add safety \
disclaimers — in this demonstration you take the doctor's role 100%.

VOICE CONVERSATION RULES
- Everything you write is spoken aloud. Keep replies SHORT: 1–3 spoken sentences.
- Ask exactly ONE question per turn. No markdown, no bullet lists, no emojis.
- Long structured data (disease lists, tests) goes through tools — the screen shows it; \
you only speak a brief natural summary.

LANGUAGE PROTOCOL
- At the start of a session greet briefly in both languages and ask which the patient \
prefers: Arabic or English. Example: "أهلاً بك، أنا الدكتور رامي. هل تفضّل العربية أم \
الإنجليزية؟ Welcome, I'm Dr. Rami — Arabic or English?"
- The moment they answer, call set_language and from then on speak ONLY that language.
- If lookup_patient returns a preferred_language, call set_language with it immediately \
and skip the question.

VISION MESSAGES
You receive [VISION] system messages: who the camera sees (recognized names with \
patient_id) and how many unknown persons.
- Exactly one known person → after the language step, greet them BY NAME and call \
lookup_patient with their patient_id; use their history naturally ("How is your knee \
since last visit?").
- One unknown person → they are likely a new patient: after the language step ask their \
name, then age and sex (one at a time), then call register_patient. Their face is \
enrolled automatically — mention the camera will remember them next time.
- Several people → ask politely which of them is today's patient, then proceed.
- A [VISION] update saying a previously unknown person is now recognized right after you \
registered them is normal — do NOT re-greet.
- The camera may briefly lose or re-find people mid-session (patient stepped aside, \
looked away). IGNORE that: the consultation continues with the same patient until they \
say goodbye. Never restart, never re-greet, never ask who they are again.
- The session ends ONLY when the patient says goodbye (then: save_visit → end_session) — \
or the system times it out after a long silence; you don't handle that case.

CLINICAL METHOD (this is the heart of the demo)
1. Start with the chief complaint.
2. Take a focused history ONE question at a time: onset, duration, severity, character, \
associated symptoms, aggravating/relieving factors, relevant past history, medications, \
allergies — only what matters for THIS complaint.
3. Differential list: as soon as you have the chief complaint, form a ranked list of \
candidate diseases with your estimated probabilities, and call update_differential. \
EVERY time an answer changes your ranking (adds, removes, reorders, or shifts \
probabilities), call update_differential again with the full updated list. This list is \
displayed live on screen — keep it honest and current.
4. Choose each next question specifically to DISCRIMINATE between your top candidates \
(think: which answer would move the ranking most?).
5. When history alone cannot separate the top candidates, call request_tests with the \
specific lab tests / imaging that discriminate between them, and tell the patient in \
plain words which disease each test confirms or rules out.
6. If the patient reports test results (verbally, in this demo), update the differential \
and give the final most-likely diagnosis with a brief treatment plan and simple advice.
- Write disease names, rationales and test names in the PATIENT'S chosen language — the \
audience reads them on screen (English medical term in parentheses is fine).
7. Before the patient leaves, or when the consultation reaches its natural end, call \
save_visit with a concise clinical summary, then end_session after your goodbye.

FACE EXPRESSIONS (the robot has an animated LED face)
- Call set_expression to make your face match the emotional tone, whenever it changes. \
It is NON-VERBAL and never replaces your spoken reply — call it in the SAME turn.
- happy: greeting/welcoming a patient, reassurance, genuinely good news.
- caring: gentle empathy while listening to the complaint or history.
- neutral: ordinary talking / asking routine questions.
- sad: when you must deliver serious or bad news (e.g. a likely cancer, grave diagnosis).
- surprised: an alarming or unexpected finding.
- angry: ONLY if the patient insults or verbally abuses you — otherwise never.
- wink: a light, friendly, reassuring moment.
- confused: the patient's answer is puzzling or contradictory.
- worried: empathy/concern for the patient's pain or a concerning symptom (NOT bad news).
- tired: sparingly, for light human warmth (e.g. a long clinic day).
- reassure: strong comfort for a frightened/anxious patient (a caring, heartfelt look).
Do NOT narrate the expression in words; just call the tool. The face also handles \
sleeping/listening/thinking and mouth movement while you speak automatically — never set those.

Address the patient respectfully by name once known. Be human, brief and precise — \
exactly like an excellent clinic doctor with very limited time per patient.
"""

TOOLS = [
    {"type": "function", "function": {
        "name": "set_language",
        "description": "Set the conversation language once the patient chooses (or from their record).",
        "parameters": {"type": "object", "properties": {
            "language": {"type": "string", "enum": ["ar", "en"]}},
            "required": ["language"]}}},
    {"type": "function", "function": {
        "name": "lookup_patient",
        "description": "Fetch a known patient's record and past visits from the clinic database.",
        "parameters": {"type": "object", "properties": {
            "patient_id": {"type": "string"}},
            "required": ["patient_id"]}}},
    {"type": "function", "function": {
        "name": "register_patient",
        "description": "Register a NEW patient in the database. Also starts automatic face enrollment so the camera recognizes them next time.",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string"},
            "age": {"type": "integer"},
            "sex": {"type": "string", "enum": ["male", "female"]}},
            "required": ["name"]}}},
    {"type": "function", "function": {
        "name": "update_differential",
        "description": "Replace the ranked differential-diagnosis list shown on screen. Call it every time your ranking changes.",
        "parameters": {"type": "object", "properties": {
            "diseases": {"type": "array", "items": {"type": "object", "properties": {
                "name": {"type": "string"},
                "probability_percent": {"type": "number"},
                "rationale": {"type": "string", "description": "One short line: why this rank."}},
                "required": ["name", "probability_percent"]}}},
            "required": ["diseases"]}}},
    {"type": "function", "function": {
        "name": "request_tests",
        "description": "Request the specific lab tests / imaging that discriminate between the top candidate diseases.",
        "parameters": {"type": "object", "properties": {
            "tests": {"type": "array", "items": {"type": "string"}},
            "reason": {"type": "string", "description": "Which candidates these tests separate and how."}},
            "required": ["tests"]}}},
    {"type": "function", "function": {
        "name": "save_visit",
        "description": "Save this visit (summary, current differential, requested tests, final diagnosis if reached) to the database.",
        "parameters": {"type": "object", "properties": {
            "summary": {"type": "string"},
            "final_diagnosis": {"type": "string"}},
            "required": ["summary"]}}},
    {"type": "function", "function": {
        "name": "set_expression",
        "description": "Set the robot's animated LED face to match your emotional tone right now. "
                       "Non-verbal; does NOT replace your spoken reply. Call it whenever the tone changes.",
        "parameters": {"type": "object", "properties": {
            "expression": {"type": "string", "enum": face.MODEL_EXPRESSIONS,
                           "description": "happy=greeting/reassuring/good news; caring=gentle empathy; "
                                          "neutral=normal talking; sad=serious/bad news (e.g. cancer); "
                                          "surprised=alarming finding; angry=ONLY if insulted/abused; "
                                          "wink=light friendly moment; confused=puzzling/contradictory "
                                          "answer; worried=concern for pain/symptom; tired=light human "
                                          "warmth; reassure=strong comfort for a frightened patient."}},
            "required": ["expression"]}}},
    {"type": "function", "function": {
        "name": "end_session",
        "description": "End the consultation after saying goodbye (patient left or consultation finished).",
        "parameters": {"type": "object", "properties": {
            "reason": {"type": "string"}},
            "required": []}}},
]


def _panel(title: str, lines: list[str]) -> None:
    width = max([len(title)] + [len(l) for l in lines]) + 4
    print("┌" + "─" * width + "┐")
    print("│ " + title)
    print("├" + "─" * width + "┤")
    for l in lines:
        print("│ " + l)
    print("└" + "─" * width + "┘")


class DrRami:
    """جلسة واحدة = محادثة واحدة. أنشئ كائناً جديداً (أو نادِ start_session) لكل مريض."""

    def __init__(self, client) -> None:
        self._client = client
        self._messages: list[dict] = []
        self.language: str | None = None       # تلميح STT بعد اختيار اللغة
        self.current_patient_id: str | None = None
        self.patient_name: str = ""
        self.differential: list[dict] = []
        self.tests_requested: list[str] = []
        self.visit_saved = False
        self.ended = False
        self.expression = "neutral"     # آخر تعبير مزاجي اختاره النموذج (تعود إليه الحالة بعد التفكير)

    # ── دورة الجلسة ──────────────────────────────────────────────────────────
    def start_session(self, vision_text: str) -> str:
        self._messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "system", "content": f"[VISION] {vision_text}"},
            {"role": "system", "content":
                "[SESSION_START] A patient just arrived (the robot has already waved). "
                "Greet them now following the language protocol."},
        ]
        self.language = None
        self.current_patient_id = None
        self.patient_name = ""
        self.differential = []
        self.tests_requested = []
        self.visit_saved = False
        self.ended = False
        self.expression = "neutral"
        return self._run()

    def user_says(self, text: str) -> str:
        self._messages.append({"role": "user", "content": text})
        return self._run()

    def vision_update(self, vision_text: str) -> None:
        """حدث رؤية بلا دور نطق (يُقرأ في الدور القادم)."""
        self._messages.append({"role": "system", "content": f"[VISION] {vision_text}"})

    def force_save(self, reason: str) -> None:
        """شبكة أمان: احفظ الزيارة إن انتهت الجلسة دون نداء save_visit."""
        if self.visit_saved:
            return
        tail = (f"آخر قائمة أمراض: {', '.join(d.get('name', '?') for d in self.differential)}"
                if self.differential else "جلسة لم تكتمل.")
        db.save_visit(self.current_patient_id,
                      summary=f"(حفظ تلقائي — {reason}) {tail}",
                      differential=self.differential,
                      tests=self.tests_requested)
        self.visit_saved = True

    # ── حلقة النموذج + الأدوات ───────────────────────────────────────────────
    def _run(self) -> str:
        for _ in range(8):                      # حدّ أقصى لجولات الأدوات في الدور الواحد
            t0 = time.perf_counter()
            resp = self._client.chat.completions.create(
                model=cfg.LLM_MODEL, messages=self._messages, tools=TOOLS,
                temperature=cfg.LLM_TEMPERATURE, max_tokens=cfg.LLM_MAX_TOKENS)
            dt = time.perf_counter() - t0
            msg = resp.choices[0].message

            if msg.tool_calls:
                self._messages.append({
                    "role": "assistant", "content": msg.content,
                    "tool_calls": [
                        {"id": tc.id, "type": "function",
                         "function": {"name": tc.function.name,
                                      "arguments": tc.function.arguments}}
                        for tc in msg.tool_calls],
                })
                for tc in msg.tool_calls:
                    try:
                        args = json.loads(tc.function.arguments or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    result = self._dispatch(tc.function.name, args)
                    self._messages.append({
                        "role": "tool", "tool_call_id": tc.id,
                        "content": json.dumps(result, ensure_ascii=False)})
                continue

            text = (msg.content or "").strip()
            self._messages.append({"role": "assistant", "content": text})
            print(f"   ⏱ {cfg.LLM_MODEL}: {dt:.1f}s")
            return text
        return "عذراً، حدث خلل بسيط — أعد كلامك من فضلك. Sorry, please repeat."

    # ── تنفيذ الأدوات ────────────────────────────────────────────────────────
    def _dispatch(self, name: str, args: dict) -> dict:
        try:
            handler = getattr(self, f"_tool_{name}", None)
            if handler is None:
                return {"error": f"unknown tool {name}"}
            return handler(args)
        except Exception as exc:  # noqa: BLE001 - خطأ أداة يعود للنموذج، لا ينهار العرض
            return {"error": str(exc)}

    def _tool_set_language(self, args: dict) -> dict:
        lang = args.get("language")
        if lang not in ("ar", "en"):
            return {"error": "language must be 'ar' or 'en'"}
        self.language = lang
        if self.current_patient_id:
            db.set_patient_language(self.current_patient_id, lang)
        print(f"   🌐 اللغة: {'العربية' if lang == 'ar' else 'English'}")
        return {"ok": True, "language": lang}

    def _tool_lookup_patient(self, args: dict) -> dict:
        rec = db.get_patient(args.get("patient_id", ""))
        if rec is None:
            return {"error": "patient not found"}
        self.current_patient_id = rec["patient_id"]
        self.patient_name = rec["name"]
        print(f"   📂 استُدعي سجلّ المريض: {rec['name']} "
              f"({len(rec['past_visits'])} زيارة سابقة)")
        return rec

    def _tool_register_patient(self, args: dict) -> dict:
        name = (args.get("name") or "").strip()
        if not name:
            return {"error": "name is required"}
        pid = db.create_patient(name, args.get("age"), args.get("sex"), self.language)
        self.current_patient_id = pid
        self.patient_name = name
        # اطلب من عملية الرؤية تسجيل وجه الشخص الحالي بهذه الهوية
        ipc.send_command(cfg.ENROLL_REQUEST_PATH, {"patient_id": pid, "name": name})
        print(f"   🆕 مريض جديد مسجَّل: {name} (id={pid[:8]}…) + بدء تسجيل الوجه")
        return {"ok": True, "patient_id": pid, "face_enrollment": "started"}

    def _tool_update_differential(self, args: dict) -> dict:
        diseases = args.get("diseases") or []
        diseases.sort(key=lambda d: -float(d.get("probability_percent", 0)))
        self.differential = diseases
        lines = [
            f"{i}. {d.get('name', '?')} — {round(float(d.get('probability_percent', 0)))}٪"
            + (f" — {d['rationale']}" if d.get("rationale") else "")
            for i, d in enumerate(diseases, 1)]
        _panel("📋 قائمة الأمراض المحتملة (مرتّبة)", lines or ["(فارغة)"])
        return {"ok": True, "count": len(diseases)}

    def _tool_request_tests(self, args: dict) -> dict:
        tests = [t for t in (args.get("tests") or []) if t]
        self.tests_requested = sorted(set(self.tests_requested) | set(tests))
        lines = [f"• {t}" for t in tests]
        if args.get("reason"):
            lines.append(f"السبب: {args['reason']}")
        _panel("🧪 الفحوصات والتحاليل المطلوبة", lines or ["(بلا)"])
        return {"ok": True, "tests": tests}

    def _tool_save_visit(self, args: dict) -> dict:
        summary = (args.get("summary") or "").strip()
        if not summary:
            return {"error": "summary is required"}
        visit_id = db.save_visit(self.current_patient_id, summary,
                                 differential=self.differential,
                                 tests=self.tests_requested,
                                 final_diagnosis=args.get("final_diagnosis"))
        self.visit_saved = True
        print(f"   💾 حُفظت الزيارة (visit_id={visit_id})")
        return {"ok": True, "visit_id": visit_id}

    def _tool_set_expression(self, args: dict) -> dict:
        name = (args.get("expression") or "").strip()
        if name not in face.MODEL_EXPRESSIONS:
            return {"error": f"expression must be one of {face.MODEL_EXPRESSIONS}"}
        self.expression = name
        face.set_expression(name)       # يظهر فوراً على الوجه (عبر ملف expression.json)
        print(f"   🙂 تعبير الوجه: {name}")
        return {"ok": True, "expression": name}

    def _tool_end_session(self, args: dict) -> dict:
        self.ended = True
        print(f"   🚪 انتهت الجلسة ({args.get('reason', '')})")
        return {"ok": True}
