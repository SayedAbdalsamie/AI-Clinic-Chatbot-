"""
Small helpers: JSON extraction from LLM output, day name normalization.
"""
import json
import re
from typing import Any, Dict, Optional

DAY_ALIASES = {
    "السبت": "Saturday", "الأحد": "Sunday", "الإثنين": "Monday", "الاثنين": "Monday",
    "الثلاثاء": "Tuesday", "الأربعاء": "Wednesday", "الخميس": "Thursday",
    "الجمعة": "Friday",
    "sat": "Saturday", "saturday": "Saturday",
    "sun": "Sunday", "sunday": "Sunday",
    "mon": "Monday", "monday": "Monday",
    "tue": "Tuesday", "tues": "Tuesday", "tuesday": "Tuesday",
    "wed": "Wednesday", "wednesday": "Wednesday",
    "thu": "Thursday", "thur": "Thursday", "thurs": "Thursday", "thursday": "Thursday",
    "fri": "Friday", "friday": "Friday",
}


def extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    """Parse first JSON object from model output (handles markdown fences)."""
    if not text:
        return None
    t = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", t)
    if fence:
        t = fence.group(1).strip()
    start = t.find("{")
    end = t.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        return json.loads(t[start : end + 1])
    except json.JSONDecodeError:
        return None


def extract_arabic_name_hint(message: str) -> Optional[str]:
    """
    استخراج الاسم من صيغ شائعة بالعربي عندما يفشل النموذج في JSON.
    مثال: «الاسم السيد محمد» ، «اسمي: أحمد علي» ، «السيد محمد» (لقب شائع في مصر)
    """
    if not message or not str(message).strip():
        return None
    t = re.sub(r"\s+", " ", message.strip())
    # لقب السيد/السيدة كسطر كامل (بدون كلمة «الاسم») — شائع في الرد على «أرسل اسمك»
    if re.match(r"^السيد(?:ة)?\s+\S", t):
        return t
    patterns = [
        r"^الاسم\s+(.+)$",
        r"^اسمي\s*[:\-،]?\s*(.+)$",
        r"^الاسم\s*[:\-،]\s*(.+)$",
        r"^اسم\s*الكامل\s*[:\-،]?\s*(.+)$",
        r"^(?:أنا|انا)\s+اسمي\s+(.+)$",
        r"^الاسم\s*هو\s+(.+)$",
        r"^اسم\s*المريض\s*[:\-،]?\s*(.+)$",
    ]
    for p in patterns:
        m = re.match(p, t, re.IGNORECASE | re.UNICODE)
        if m:
            name = m.group(1).strip()
            if len(name) >= 2:
                return name
    return None


def looks_like_plain_arabic_name_reply(text: str) -> bool:
    """
    سطر يبدو كاسم شخص (عربي فقط) عندما نطلب الاسم في الحجز فقط.
    يستبعد الجمل التي تبدأ بطلب حجز/يوم/دكتور لتقليل الأخطاء.
    """
    if not text or not str(text).strip():
        return False
    t = re.sub(r"\s+", " ", text.strip())
    if len(t) < 2 or len(t) > 120:
        return False
    # أرقام طويلة = هاتف أو عمر في جملة
    if re.search(r"\d{5,}", t):
        return False
    bad_starts = (
        "يوم",
        "عاوز",
        "عايز",
        "أريد",
        "اريد",
        "احجز",
        "حجز",
        "موعد",
        "دكتور",
        "د.",
        "د ",
        "الدكتور",
        "من فضلك",
        "ممكن",
        "لو سمحت",
        "السبت",
        "الأحد",
        "الاحد",
        "الاثنين",
        "الإثنين",
        "الثلاثاء",
        "الأربعاء",
        "الاربعاء",
        "الخميس",
        "الجمعة",
    )
    tl = t.lower()
    for b in bad_starts:
        if tl.startswith(b) or t.startswith(b):
            return False
    # عربي + مسافات وعلامات بسيطة
    if not re.match(r"^[\u0600-\u06FF\s\-\.']+$", t):
        return False
    parts = [p for p in t.split() if p]
    if len(parts) < 1:
        return False
    # على الأقل كلمتان أو كلمة واحدة طويلة (٣ أحرف فأكثر)
    if len(parts) == 1 and len(parts[0]) < 3:
        return False
    return True


def normalize_day(day: str) -> str:
    """يحوّل اليوم إلى اسم إنجليزي (Saturday…) للتوافق مع منطق قديم."""
    if not day:
        return ""
    d = str(day).strip()
    low = d.lower()
    if low in DAY_ALIASES:
        return DAY_ALIASES[low]
    for full in set(DAY_ALIASES.values()):
        if full.lower() == low:
            return full
    return d


# مطابقة clinic_data.json (الاثنين بكتابة الملف)
_EN_TO_AR_WEEKDAY = {
    "Saturday": "السبت",
    "Sunday": "الأحد",
    "Monday": "الاثنين",
    "Tuesday": "الثلاثاء",
    "Wednesday": "الأربعاء",
    "Thursday": "الخميس",
    "Friday": "الجمعة",
}


def normalize_booking_weekday_ar(day: str) -> str:
    """
    يوحّد يوم الحجز إلى الصيغة العربية المستخدمة في clinic_data.json
    (أيام عمل الأطباء). يقبل عربي/إنجليزي ومرادفات.
    """
    if not day:
        return ""
    eng = normalize_day(str(day).strip())
    if eng in _EN_TO_AR_WEEKDAY:
        return _EN_TO_AR_WEEKDAY[eng]
    raw = str(day).strip()
    for ar in _EN_TO_AR_WEEKDAY.values():
        if raw == ar or ar in raw:
            return ar
    if "إثنين" in raw or "اثنين" in raw:
        return "الاثنين"
    return raw
