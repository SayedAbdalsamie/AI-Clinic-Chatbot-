"""
ترجمة أخطاء Gemini إلى شرح عربي للمستخدم (بدون كشف أسرار مثل مفاتيح API).
"""
import re
from typing import Optional


def redact_secrets(text: str) -> str:
    """إخفاء مفاتيح Google تبدأ بـ AIza إن وُجدت في نص الخطأ."""
    if not text:
        return ""
    return re.sub(r"AIza[0-9A-Za-z_-]{20,}", "[مفتاح مخفي لا يُعرض]", text)


def user_friendly_gemini_message(
    raw_error: str,
    model_name: str,
    api_key_configured: bool,
) -> str:
    """
    يبني رسالة عربية توضّح السبب المحتمل بناءً على نص الخطأ التقني.
    """
    raw = redact_secrets((raw_error or "").strip())
    low = raw.lower()

    lines = [
        "لم يتصل التطبيق بنموذج Gemini.",
        "السبب المحتمل (حسب ما أبلغتنا واجهة Google):",
        "",
    ]

    if not api_key_configured or "missing" in low and "gemini_api_key" in low.replace(" ", "_"):
        lines.append("• لم يُضبط مفتاح GEMINI_API_KEY (ملف .env في مجلد المشروع أو متغير البيئة).")
        lines.append("  أنشئ مفتاحاً من Google AI Studio وضَعه في `.env` ثم أعد تشغيل السيرفر.")
    elif any(x in low for x in ("401", "403", "api key not valid", "invalid api key", "permission denied", "unauthenticated")):
        lines.append("• المفتاح مرفوض أو غير صالح (منتهٍ، ملغى، أو نسخة خاطئة).")
        lines.append("  أنشئ مفتاحاً جديداً من AI Studio، ضعه في `.env`، ولا تشاركه في الدردشة أو Git.")
    elif any(x in low for x in ("404", "not found", "is not found", "invalid model", "unknown model")):
        lines.append(f"• اسم النموذج غير متاح لهذا المفتاح أو مكتوب خطأ: {model_name}")
        lines.append("  جرّب في .env: GEMINI_MODEL=gemini-2.0-flash أو gemini-1.5-flash")
    elif any(x in low for x in ("429", "quota", "resource exhausted", "rate limit", "too many requests")):
        lines.append("• تجاوز الحصة أو الحد (طلبات كثيرة أو خطة مجانية ممتلئة).")
        lines.append("  انتظر قليلاً أو راجع الحصص في Google AI Studio.")
    elif "billing" in low or "payment" in low:
        lines.append("• قد تكون هناك مشكلة فوترة أو تفعيل على مشروع Google المرتبط بالمفتاح.")
    elif "blocked" in low or "safety" in low or "no candidates" in low:
        lines.append("• الرد حُظر بواسطة فلاتر الأمان أو لم يُرجع النموذج محتوى (نادر مع أسئلة عادية).")
        lines.append("  أعد صياغة السؤال أو جرّب نموذجاً آخر.")
    elif "empty text" in low:
        lines.append("• وصل رد فارغ من Google (أحياناً مع حظر جزئي). جرّب نموذجاً آخر أو أعد المحاولة.")
    elif any(x in low for x in ("connection", "timeout", "network", "resolve", "refused", "unreachable")):
        lines.append("• مشكلة اتصال بالإنترنت أو جدار ناري يمنع الوصول لخوادم Google.")
    elif "install google-generativeai" in low:
        lines.append("• الحزمة google-generativeai غير مثبتة: نفّذ pip install google-generativeai")
    else:
        snippet = raw[:280] + ("…" if len(raw) > 280 else "")
        lines.append(f"• تفاصيل تقنية (مختصرة): {snippet}")

    lines.extend(
        [
            "",
            f"النموذج المضبوط حالياً: {model_name}",
            "تأكد أن السيرفر أُعيد تشغيله بعد تعديل `.env`.",
        ]
    )
    return "\n".join(lines)


def is_llm_error_response(text: str) -> bool:
    return bool(text and text.strip().startswith("[LLM error"))
