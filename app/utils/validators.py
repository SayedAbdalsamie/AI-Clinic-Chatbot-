"""
Input validation: phone numbers (Egypt-oriented), age, required booking fields.
"""
import re
from typing import Any, Dict, List, Optional

REQUIRED_BOOKING_FIELDS = ["name", "phone", "age", "specialty", "doctor", "day", "time"]


def normalize_phone(phone: str) -> str:
    """Strip spaces/dashes; keep digits and leading + for checks."""
    if not phone or not isinstance(phone, str):
        return ""
    return re.sub(r"[\s\-]", "", phone.strip())


def validate_phone(phone: str) -> bool:
    """
    Egyptian mobile: 01xxxxxxxxx (11 digits) after optional +20.
    Also accepts 10-digit local if starts with 1 (edge cases).
    """
    p = normalize_phone(phone)
    digits = re.sub(r"\D", "", p)
    if digits.startswith("20") and len(digits) >= 12:
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("01"):
        return True
    if len(digits) == 10 and digits.startswith("1"):
        return True
    return False


def validate_age(age: Any) -> bool:
    try:
        a = int(age)
        return 0 < a <= 120
    except (TypeError, ValueError):
        return False


def missing_booking_fields(data: Dict[str, Any]) -> List[str]:
    """Return list of required keys that are empty or invalid."""
    missing = []
    for key in REQUIRED_BOOKING_FIELDS:
        val = data.get(key)
        if val is None or (isinstance(val, str) and not str(val).strip()):
            missing.append(key)
            continue
        if key == "age" and not validate_age(val):
            missing.append(key)
        if key == "phone" and val and not validate_phone(str(val)):
            missing.append(key)
        if key == "time" and normalize_time_slot(str(val)) is None:
            missing.append(key)
    return missing


def normalize_time_slot(t: Any) -> Optional[str]:
    """
    يحوّل إدخال المستخدم إلى أحد المواعيد: 18:00، 19:00، 20:00.
    يدعم: 7 مساءً، 7مساءً، (19:00)، الساعة 7، 6/7/8، 18:00، إلخ.
    """
    if t is None:
        return None
    raw = str(t).strip()
    if not raw:
        return None
    # أرقام عربية → لاتينية
    raw = raw.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    # صيغة 18:00 / 19:00 / 20:00 في أي مكان في النص
    m = re.search(r"(?<![0-9])(18|19|20)\s*:\s*0*0(?![0-9])", raw)
    if m:
        return f"{m.group(1)}:00"
    # إزالة الحروف العربية الشائعة مع الإبقاء على الأرقام والأقواس
    de_ar = re.sub(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]+", " ", raw)
    compact = re.sub(r"[\s\u200c\u200f\u061c]+", "", de_ar.lower())
    compact = re.sub(r"[^0-9:()pm.]", "", compact)  # إبقاء pm للإنجليزية
    if compact in ("18:00", "19:00", "20:00"):
        return compact
    if compact in ("6pm", "6:00pm", "6", "18"):
        return "18:00"
    if compact in ("7pm", "7:00pm", "7", "19"):
        return "19:00"
    if compact in ("8pm", "8:00pm", "8", "20"):
        return "20:00"
    m = re.match(r"^(\d{1,2}):(\d{2})$", compact)
    if m:
        h, mm = int(m.group(1)), m.group(2)
        if h in (18, 19, 20) and int(mm) == 0:
            return f"{h:02d}:00"
        if h in (6, 7, 8) and int(mm) == 0:
            return {6: "18:00", 7: "19:00", 8: "20:00"}[h]
    # "7(19:00)" بعد إزالة العربية قد يصبح "7(19:00)"
    m = re.match(r"^([678])\((18|19|20):00\)$", compact)
    if m:
        return f"{m.group(2)}:00"
    # رقم واحد فقط 6 أو 7 أو 8 = مساءً (أو 7.0 من JSON)
    m = re.match(r"^([678])(\.0+)?$", compact)
    if m:
        return {"6": "18:00", "7": "19:00", "8": "20:00"}[m.group(1)]
    return None


def extract_booking_time_hint(message: str) -> Optional[str]:
    
    if not message or not str(message).strip():
        return None
    m = message.strip()
    if len(m) > 45 and not re.search(r"(18|19|20)\s*:\s*0*0", m):
        return None
    return normalize_time_slot(m)
