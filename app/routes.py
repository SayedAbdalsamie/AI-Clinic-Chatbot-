"""
HTTP routes: chat UI, JSON API for messages, health check.
Orchestrates RAG vs booking vs unrelated; privacy-safe responses.
"""
import json
import re
import uuid
import logging

from flask import Blueprint, current_app, jsonify, render_template, request

import config

from app.services.email_service import send_booking_confirmation
from app.utils.clinic_responses import (
    build_clinic_intro_ar,
    build_specialty_detail_ar,
    find_matching_specialty,
    is_clinic_identity_question,
)
from app.utils.gemini_user_errors import user_friendly_gemini_message
from app.utils.helpers import (
    extract_arabic_name_hint,
    looks_like_plain_arabic_name_reply,
    normalize_booking_weekday_ar,
)
from app.utils.validators import (
    extract_booking_time_hint,
    missing_booking_fields,
    normalize_time_slot,
    validate_phone,
    validate_age,
)

log = logging.getLogger(__name__)

bp = Blueprint("main", __name__)

def _llm_failure_reply(llm) -> str:
    """شرح عربي لسبب فشل آخر استدعاء لـ Gemini."""
    raw = getattr(llm, "last_generate_error", None) or "unknown"
    return user_friendly_gemini_message(
        raw,
        getattr(llm, "model_name", "?"),
        bool((getattr(llm, "api_key", "") or "").strip()),
    )


def _user_asks_why_gemini_down(text: str) -> bool:
    """المستخدم يسأل صراحة عن تعطل / عدم اتصال الذكاء الاصطناعي."""
    t = (text or "").lower()
    patterns = (
        r"مش\s*متصل",
        r"مش\s*شغال",
        r"مش\s*شغالة",
        r"ليه\s*الموديل",
        r"ليش\s*الموديل",
        r"ليه\s*الذكاء",
        r"ليش\s*الذكاء",
        r"ليش\s*مش\s*",
        r"ليه\s*مش\s*",
        r"النموذج\s*مش",
        r"gemini\s*مش",
        r"الاتصال\s*بالموديل",
        r"الاتصال\s*بالنموذج",
        r"الموديل\s*مش\s*متصل",
        r"الذكاء\s*الاصطناعي\s*مش",
        r"عاوز\s*اعرف.*مش\s*متصل",
        r"عايز\s*اعرف.*مش\s*متصل",
        r"why\s*.*\s*(model|gemini|not\s*work)",
    )
    return any(re.search(p, t) for p in patterns)


ASK_MISSING = {
    "name": "من فضلك أرسل اسمك الكامل لإتمام الحجز.",
    "phone": "من فضلك أرسل رقم هاتفك المصري (مثال: 01xxxxxxxxx).",
    "age": "من فضلك أرسل عمرك (رقم).",
    "specialty": "ما التخصص المطلوب؟ (مثال: قلب، جلدية، أطفال…)",
    "doctor": "من فضلك حدد اسم الطبيب من قائمة العيادة.",
    "day": "ما اليوم المناسب؟ (مثال: السبت، الأحد…) — العيادة مغلقة الجمعة.",
    "time": "اختر الموعد: 6 مساءً (18:00) أو 7 مساءً (19:00) أو 8 مساءً (20:00).",
}


def _fallback_intent(text: str) -> str:
    t = (text or "").lower()
    booking_kw = r"حجز|موعد|احجز|book|appointment|reserve|أريد دكتور|دكتور"
    clinic_kw = (
        r"عيادة|طبيب|دكتور|مواعيد|ساعات|أين|سعر|تخصص|مين|من\s*انتم|اسم\s*العياد|"
        r"clinic|doctor|schedule|price|hour"
    )
    if re.search(booking_kw, t):
        return "booking"
    if re.search(clinic_kw, t):
        return "rag"
    return "open"


def _process_message(session_id: str, user_message: str) -> str:
    app = current_app
    if not user_message or not str(user_message).strip():
        return "كيف يمكنني مساعدتك؟"

    # Lazy RAG init
    if not app.rag._index:
        try:
            app.rag.load_or_build()
            app.booking.set_clinic_data(app.rag.get_clinic_data())
        except Exception as e:
            log.exception(e)
            return "عذراً، النظام غير جاهز حالياً. حاول لاحقاً."

    llm = app.llm

    if _user_asks_why_gemini_down(user_message):
        hint = getattr(llm, "last_generate_error", None)
        if hint:
            return _llm_failure_reply(llm)
        return user_friendly_gemini_message(
            "لم يُسجّل بعد خطأ من Google في هذه الجلسة. إذا كان الخطأ يظهر عند إرسال رسالة عادية، "
            "أرسل رسالة ثم اسأل نفس السؤال مرة أخرى ليُعرض آخر سبب تقني.",
            llm.model_name,
            bool(llm.api_key),
        )

    sess = app.chat_sessions.setdefault(
        session_id, {"partial": {}, "booking_active": False}
    )
    sess.setdefault("booking_active", False)
    sess.setdefault("partial", {})

    # متابعة الحجز متعدد الخطوات: لا نصنّف رد الاسم/الهاتف كـ «غير متعلق»
    partial = sess.get("partial") or {}
    in_booking_flow = sess.get("booking_active") or bool(partial)

    if in_booking_flow:
        intent = "booking"
    else:
        intent = llm.classify_intent(user_message)
        if not intent:
            intent = _fallback_intent(user_message)
        if intent in ("open", "unrelated"):
            ans = llm.open_conversational_turn(user_message)
            if ans.startswith("[LLM error"):
                return _llm_failure_reply(llm)
            return ans

    if intent == "rag":
        data = app.rag.get_clinic_data()
        if is_clinic_identity_question(user_message):
            return build_clinic_intro_ar(data)
        matched_spec = find_matching_specialty(user_message, data)
        if matched_spec:
            return build_specialty_detail_ar(matched_spec)
        ctx = app.rag.retrieve(user_message)
        ans = llm.answer_rag(user_message, ctx)
        if "[LLM error" in ans:
            if ctx:
                return (
                    "تعذر صياغة الرد تلقائياً. هذه مقتطفات من معلومات العيادة:\n\n"
                    + ctx[:2000]
                )
            ans = llm.open_conversational_turn(
                user_message,
                extra_hint="لم يُسترجع سياق محدد من بيانات العيادة لهذا السؤال؛ أجب بما يناسب فهمك للرسالة ووجّه بلطف لسؤال عن العيادة إن لزم.",
            )
            if ans.startswith("[LLM error"):
                return _llm_failure_reply(llm)
            return ans
        return ans

    # booking (نفس الجلسة sess أعلاه)
    partial = sess["partial"]
    merged = llm.extract_booking(user_message, partial)
    if "[LLM error" not in str(merged):
        sess["partial"] = merged
    data = dict(sess["partial"])

    # دعم الأسماء العربية الطويلة: «الاسم السيد ...» إذا كان الحقل name ناقصًا
    if not (data.get("name") and str(data["name"]).strip()):
        hint = extract_arabic_name_hint(user_message)
        if hint:
            data["name"] = hint
            sess["partial"] = data
        elif looks_like_plain_arabic_name_reply(user_message):
            # ردود مثل «محمد أحمد» بدون «اسمي:» عندما يطلب النظام الاسم فقط
            data["name"] = user_message.strip()
            sess["partial"] = data

    if data.get("day"):
        data["day"] = normalize_booking_weekday_ar(str(data["day"]))
    # الوقت: من الحقول المستخرجة أو من نص الرسالة مباشرة (7، 7 مساءً، (19:00)، …)
    nt_from_data = None
    if data.get("time") is not None and str(data["time"]).strip():
        nt_from_data = normalize_time_slot(str(data["time"]))
    nt_from_msg = extract_booking_time_hint(user_message)
    nt_final = nt_from_data or nt_from_msg
    if nt_final:
        data["time"] = nt_final
        sess["partial"] = data
    if data.get("age") is not None:
        try:
            data["age"] = int(re.sub(r"\D", "", str(data["age"])) or 0) or data["age"]
        except Exception:
            pass

    sess["partial"] = data
    missing = missing_booking_fields(data)
    if missing:
        sess["booking_active"] = True
        first = missing[0]
        return ASK_MISSING.get(first, f"نحتاج: {', '.join(missing)}")

    if not validate_phone(str(data.get("phone", ""))):
        sess["booking_active"] = True
        return ASK_MISSING["phone"]
    if not validate_age(data.get("age")):
        sess["booking_active"] = True
        return ASK_MISSING["age"]

    b, patients_before, err = app.booking.add_booking(
        name=str(data["name"]),
        phone=str(data["phone"]),
        age=int(data["age"]),
        specialty=str(data["specialty"]),
        doctor=str(data["doctor"]),
        day=str(data["day"]),
        time=str(data["time"]),
    )
    if err:
        sess["booking_active"] = True
        return err

    sess["partial"] = {}
    sess["booking_active"] = False
    email_to = str(data.get("email") or data.get("user_email") or "").strip()
    clinic_nm = (
        app.rag.get_clinic_data().get("clinic_info", {}).get("name", "العيادة")
    )
    if email_to and "@" in email_to:
        send_booking_confirmation(
            email_to,
            b.name,
            b.doctor,
            b.day,
            b.time,
            patients_before,
            clinic_name=clinic_nm,
        )
    else:
        send_booking_confirmation(
            "",
            b.name,
            b.doctor,
            b.day,
            b.time,
            patients_before,
            clinic_name=clinic_nm,
        )

    return (
        f"تم تأكيد الحجز.\n"
        f"الطبيب: {b.doctor}\n"
        f"اليوم: {b.day} — الموعد: {b.time}\n"
        f"عدد المرضى أمامك في هذا الموعد: {patients_before}\n\n"
        f"شكراً لاختيارك {clinic_nm}."
    )


@bp.route("/")
def index():
    try:
        with open(config.CLINIC_DATA_PATH, "r", encoding="utf-8") as f:
            nm = json.load(f).get("clinic_info", {}).get("name", "العيادة")
    except Exception:
        nm = "العيادة"
    return render_template("chat.html", clinic_name=nm)


@bp.route("/api/chat", methods=["POST"])
def api_chat():
    body = request.get_json(force=True, silent=True) or {}
    msg = (body.get("message") or "").strip()
    session_id = body.get("session_id") or str(uuid.uuid4())
    try:
        reply = _process_message(session_id, msg)
    except Exception as e:
        log.exception(e)
        reply = "حدث خطأ. حاول مرة أخرى."
    return jsonify({"reply": reply, "session_id": session_id})


@bp.route("/api/health")
def health():
    ok = current_app.rag._index is not None
    return jsonify({"status": "ok" if ok else "degraded", "rag_ready": ok})
