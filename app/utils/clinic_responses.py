"""
ردود عربية جاهزة من بيانات العيادة (clinic_data.json بالعربي).
كل النصوص تُؤخذ من JSON قدر الإمكان.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional

# مرادفات للتخصصات — المفتاح يطابق حقل name في JSON بالضبط
SPECIALTY_ALIASES_AR: Dict[str, List[str]] = {
    "القلب": [
        "cardiology", "cardio", "heart", "قلب", "القلب", "القلبية", "أمراض القلب",
    ],
    "الجلدية": [
        "dermatology", "derma", "skin", "جلد", "جلدية", "الجلد", "تجميل",
    ],
    "الأطفال": [
        "pediatrics", "pediatric", "child", "أطفال", "الأطفال", "طفل", "اطفال", "حديثي الولادة",
    ],
    "العظام": [
        "orthopedics", "ortho", "bone", "bones", "joint", "عظام", "المفاصل", "كسور",
    ],
    "المخ والأعصاب": [
        "neurology", "neuro", "brain", "nerve", "مخ", "أعصاب", "الأعصاب", "عصب", "اعصاب",
    ],
    "أنف وأذن وحنجرة": [
        "ent", "ear", "nose", "throat", "أنف", "أذن", "حنجرة", "انف واذن", "انف و أذن",
    ],
    "العيون": [
        "ophthalmology", "eye", "eyes", "vision", "عيون", "العيون", "بصرة", "نظر",
    ],
    "نساء وتوليد": [
        "gynecology", "gyneco", "women", "pregnancy", "نساء", "توليد", "الحمل", "نسائية", "نساء وتوليد",
    ],
    "الأسنان": [
        "dentistry", "dental", "dentist", "teeth", "tooth", "أسنان", "الأسنان", "سن",
    ],
    "باطنة عامة": [
        "general", "gp", "internal", "باطنة", "عام", "طب عام", "تشخيص", "باطني",
    ],
}


def _norm_text(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    s = s.lower().strip()
    s = re.sub(r"[\u0640\u0610-\u061A\u064B-\u065F]", "", s)
    return s


def is_clinic_identity_question(message: str) -> bool:
    """من أنتم؟ مين العيادة؟ تعريف بالعيادة…"""
    t = _norm_text(message)
    if len(t) > 120:
        return False
    patterns = [
        r"من\s*انتم",
        r"مين\s*انتم",
        r"انتو\s*مين",
        r"انتم\s*مين",
        r"مين\s*انتو",
        r"مين\s*العياد",
        r"شو\s*اسم",
        r"ما\s*اسم",
        r"اسم\s*العياد",
        r"عرفني\s*بالعياد",
        r"تعريف\s*بالعياد",
        r"مين\s*انتم",
        r"who\s*are\s*you",
        r"what\s*is\s*the\s*clinic",
        r"clinic\s*name",
    ]
    return any(re.search(p, t) for p in patterns)


def _format_days_ar(days: List[str]) -> str:
    """أيام العمل كما في JSON (عربي)."""
    return "، ".join(str(d).strip() for d in days if d)


def _format_times_ar(times: List[str]) -> str:
    parts = []
    for t in times:
        if t == "18:00":
            parts.append("6 مساءً")
        elif t == "19:00":
            parts.append("7 مساءً")
        elif t == "20:00":
            parts.append("8 مساءً")
        else:
            parts.append(t)
    return "، ".join(parts)


def _format_experience_ar(exp: str) -> str:
    s = (exp or "").strip()
    m = re.match(r"^(\d+)\s*years?$", s, re.I)
    if m:
        return f"{m.group(1)} عامًا"
    return s


def build_clinic_intro_ar(clinic_data: Dict[str, Any]) -> str:
    """قائمة التخصصات وأسماء الأطباء من البيانات."""
    info = clinic_data.get("clinic_info", {})
    clinic_name = info.get("name", "العيادة")
    loc = info.get("location", "")
    hours = info.get("working_hours", "")
    phone = info.get("phone", "")
    desc = info.get("description", "")
    lines: List[str] = []
    lines.append(f"نحن {clinic_name}.")
    if loc:
        lines.append(f"الموقع: {loc}.")
    if desc:
        lines.append(desc)
    lines.append(f"مواعيد العمل: {hours} — للاستفسار: {phone}.")
    lines.append("")
    lines.append("التخصصات المتوفرة وأسماء الأطباء:")
    for spec in clinic_data.get("specialties", []):
        sname = spec.get("name", "")
        docs = spec.get("doctors", [])
        names = "، ".join(d.get("name", "") for d in docs)
        lines.append(f"• {sname}: {names}")
    lines.append(
        "\nيمكنك السؤال عن أي تخصص بالتفصيل أو طلب حجز موعد."
    )
    return "\n".join(lines)


def _alias_matches_text(alias: str, t: str) -> bool:
    na = _norm_text(alias)
    if not na:
        return False
    if na.isascii() and len(na) <= 4:
        return re.search(rf"(?<![a-z0-9]){re.escape(na)}(?![a-z0-9])", t) is not None
    return na in t


def find_matching_specialty(message: str, clinic_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """تخصص واحد إذا تركز السؤال عليه."""
    t = _norm_text(message)
    if not t or is_clinic_identity_question(message):
        return None
    best: Optional[str] = None
    best_score = 0
    for spec in clinic_data.get("specialties", []):
        key = spec.get("name", "")
        aliases = SPECIALTY_ALIASES_AR.get(key, [])
        score = 0
        key_n = _norm_text(key)
        for a in aliases:
            if _alias_matches_text(a, t):
                score += max(len(_norm_text(a)), 2)
        if key_n and key_n in t:
            score += 6
        if score > best_score:
            best_score = score
            best = key
    if best_score < 4:
        return None
    for spec in clinic_data.get("specialties", []):
        if spec.get("name") == best:
            return spec
    return None


def build_specialty_detail_ar(spec: Dict[str, Any]) -> str:
    """تفاصيل الأطباء من JSON مباشرة."""
    ar_name = spec.get("name", "")
    desc = spec.get("description", "")
    lines: List[str] = [
        f"تخصص {ar_name}",
        "",
        f"نبذة عن التخصص: {desc}",
        "",
        "الأطباء والتفاصيل:",
        "",
    ]
    for i, doc in enumerate(spec.get("doctors", []), start=1):
        name = doc.get("name", "")
        bio = doc.get("bio", "")
        exp = _format_experience_ar(doc.get("experience", ""))
        days = _format_days_ar(doc.get("working_days", []))
        times = _format_times_ar(doc.get("working_hours", []))
        price = doc.get("price", "")
        lines.append(f"━━━ {i}) {name} ━━━")
        lines.append(f"• الخبرة: {exp}")
        lines.append(f"• أيام العمل: {days}")
        lines.append(f"• أوقات الحجز المتاحة: {times}")
        lines.append(f"• سعر الكشف: {price} جنيه مصري")
        lines.append(f"• نبذة: {bio}")
        lines.append("")
    lines.append(
        "للحجز: اذكر الاسم والهاتف والعمر والتخصص واسم الطبيب واليوم والموعد (6 أو 7 أو 8 مساءً)."
    )
    return "\n".join(lines).strip()
