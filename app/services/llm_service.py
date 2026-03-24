"""
Google Gemini API: تصنيف النية، استخراج الحجز، إجابات RAG، وحوار مفتوح.
يتطلب متغير البيئة GEMINI_API_KEY (لا تضع المفتاح في الكود أو ترفعه لـ Git).
"""
import json
import logging
from typing import Any, Dict, List, Optional

from config import GEMINI_API_KEY, GEMINI_MODEL
from app.utils.helpers import extract_json_object

log = logging.getLogger(__name__)

# جملة تُضاف عند إعادة المحاولة بدون JSON mode الرسمي
_JSON_SUFFIX = "\n\nOutput ONLY one valid JSON object. No markdown, no explanation."


def _text_from_response(response) -> str:
    """
    استخراج النص بأمان: أحياناً response.text يرمي ValueError (محتوى محظور، parts فارغة، إلخ).
    """
    if response is None:
        return ""
    try:
        t = getattr(response, "text", None)
        if t and str(t).strip():
            return str(t).strip()
    except (ValueError, AttributeError):
        pass
    texts: List[str] = []
    for cand in getattr(response, "candidates", None) or []:
        content = getattr(cand, "content", None)
        if not content:
            continue
        for part in getattr(content, "parts", None) or []:
            txt = getattr(part, "text", None)
            if txt:
                texts.append(txt)
    return "".join(texts).strip()


class LLMService:
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = (api_key or GEMINI_API_KEY or "").strip()
        self.model_name = (model or GEMINI_MODEL).strip()
        # آخر خطأ من آخر استدعاء generate (لشرح «ليه الموديل مش متصل» للمستخدم)
        self.last_generate_error: Optional[str] = None

    def generate(
        self,
        prompt: str,
        system: str = "",
        temperature: float = 0.2,
        json_mode: bool = False,
    ) -> str:
        """استدعاء Gemini؛ json_mode يُفعّل response_mime_type ثم يُعاد المحاولة بدونه عند الفشل."""
        self.last_generate_error = None
        if not self.api_key:
            self.last_generate_error = "Missing GEMINI_API_KEY"
            return "[LLM error: Missing GEMINI_API_KEY. Set the environment variable.]"

        try:
            import google.generativeai as genai
        except ImportError as e:
            self.last_generate_error = str(e)
            return f"[LLM error: install google-generativeai — {e}]"

        genai.configure(api_key=self.api_key)

        sys_inst = system.strip() if system else None
        attempts: List[tuple] = []
        if json_mode:
            attempts.append((True, prompt))
            attempts.append((False, prompt + _JSON_SUFFIX))
        else:
            attempts.append((False, prompt))

        last_err: Optional[str] = None
        for use_json_mime, effective_prompt in attempts:
            gen_config: Dict[str, Any] = {"temperature": temperature}
            if use_json_mime:
                gen_config["response_mime_type"] = "application/json"

            try:
                model = genai.GenerativeModel(
                    model_name=self.model_name,
                    system_instruction=sys_inst,
                    generation_config=gen_config,
                )
                safety_settings = [
                    {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_ONLY_HIGH"},
                    {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_ONLY_HIGH"},
                    {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_ONLY_HIGH"},
                    {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_ONLY_HIGH"},
                ]
                try:
                    response = model.generate_content(
                        effective_prompt,
                        safety_settings=safety_settings,
                    )
                except TypeError:
                    response = model.generate_content(effective_prompt)
            except Exception as e:
                last_err = str(e)
                self.last_generate_error = last_err
                log.warning("Gemini generate_content failed: %s", last_err)
                # نموذج لا يدعم JSON MIME — جرّب المحاولة التالية في القائمة
                continue

            if not getattr(response, "candidates", None):
                fb = getattr(response, "prompt_feedback", None)
                last_err = f"no candidates (blocked or empty). feedback={fb}"
                self.last_generate_error = last_err
                log.warning("Gemini: %s", last_err)
                continue

            text = _text_from_response(response)
            if text:
                return text
            last_err = "empty text after extraction"
            self.last_generate_error = last_err
            log.warning("Gemini: %s", last_err)

        self.last_generate_error = last_err or "unknown"
        return f"[LLM error: {self.last_generate_error}]"

    def classify_intent(self, user_message: str) -> str:
        """
        Returns one of: rag, booking, open, unrelated (legacy), or empty string if LLM failed.
        «open» = رسالة عامة يتولى النموذج الرد عليها بحرية (تحية، شكر، سؤال غير واضح، حوار خفيف).
        """
        system = """You classify user messages for an Egyptian medical clinic chatbot.
Output ONLY valid JSON: {"intent":"rag"|"booking"|"open"}
- rag: عن العيادة، الأطباء، التخصصات، المواعيد، الأسعار، الموقع، ساعات العمل، أو أي استعلام طبي/إداري عن العيادة
- booking: حجز موعد، تأكيد حجز، أو إعطاء بيانات للحجز (اسم، هاتف، يوم، طبيب…)
- open: تحية، شكر، مجاملة، سؤال عام غير مرتبط مباشرة بالعيادة، طقس، نكتة، حديث عادي — أي شيء ليس واضحاً أنه استعلام عن بيانات العيادة أو حجز
استخدم open بدل رفض المستخدم؛ لا تستخدم intent اسمه unrelated."""
        prompt = f'User message: """{user_message}"""\nJSON only:'
        raw = self.generate(prompt, system=system, temperature=0.1, json_mode=True)
        if raw.startswith("[LLM error"):
            return ""
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            obj = extract_json_object(raw) or {}
        intent = (obj.get("intent") or "").lower().strip()
        if intent == "unrelated":
            intent = "open"
        if intent not in ("rag", "booking", "open"):
            return ""
        return intent

    def open_conversational_turn(
        self, user_message: str, extra_hint: str = ""
    ) -> str:
        """
        رد حر يفهمه النموذج من سياق الرسالة — بدون جملة رفض ثابتة.
        """
        system = """أنت مساعد ذكي لعيادة طبية في مصر (مثلاً عيادة سمارت كير / المنصورة).
- افهم رسالة المستخدم ونيةها (تحية، شكر، سؤال عام، مزح، موضوع خارج العيادة، استفسار غامض…).
- ردّ بالعربية بأسلوب طبيعي ومتنوع؛ لا تكرر نفس الجملة في كل مرة.
- اذكر اسم العيادة بالصيغة العربية الشائعة إن كان معروفاً من سياق المحادثة.
- أنت لست طبيباً تشخّص من الأعراض؛ إن سُئلت عن تشخيص طبي وجّه بلطف لمراجعة طبيب في العيادة.
- لا تذكر أسماء مرضى أو حجوزات أو أرقام هواتف لأشخاص آخرين.
- إن كان الموضوع بعيداً عن العيادة، صغِ الرد ثم وجّه بلطف إلى أنك تستطيع مساعدته في معلومات العيادة أو حجز موعد — بصياغة تختارها أنت وليست قالباً ثابتاً."""
        hint_block = f"\nملاحظة إضافية للسياق: {extra_hint}\n" if extra_hint.strip() else ""
        prompt = f"{hint_block}رسالة المستخدم:\n{user_message}\n\nردّك المباشر للمستخدم:"
        return self.generate(prompt, system=system, temperature=0.55, json_mode=False)

    def extract_booking(
        self, user_message: str, partial: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Extract booking fields; merge with partial state."""
        partial = partial or {}
        system = """Extract appointment booking fields from the user message.
Output ONLY JSON with keys (use null if unknown):
name (full name as written; Arabic names with ال/السيد/عدة كلمات are valid),
phone, age (number), specialty, doctor, day (Arabic weekday e.g. السبت or English), time (18:00 / 19:00 / 20:00 or 6pm/7pm/8pm).
specialty and doctor names in Arabic as users say them (e.g. د. أحمد علي، القلب).
Optional: email (only if user gave an email for confirmation).
If the user only provides a name in Arabic (e.g. "الاسم محمد أحمد" or "اسمي: ..."), put it in "name" only.
Do not invent names or phones."""
        ctx = json.dumps(partial, ensure_ascii=False)
        prompt = f"Already known (merge, new message overrides): {ctx}\n\nNew user message: {user_message}\nJSON only:"
        raw = self.generate(prompt, system=system, temperature=0.1, json_mode=True)
        if raw.startswith("[LLM error"):
            return dict(partial)
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            obj = extract_json_object(raw) or {}
        out = dict(partial)
        for k in ("name", "phone", "age", "specialty", "doctor", "day", "time", "email", "user_email"):
            v = obj.get(k)
            if v is not None and v != "" and v != "null":
                out[k] = v
        return out

    def answer_rag(self, user_question: str, context: str) -> str:
        system = """أنت مساعد عيادة طبية في مصر.
قواعد إلزامية:
- اكتب الإجابة بالعربية فقط (فصحى مبسطة وواضحة).
- استخدم اسم العيادة والأطباء والتخصصات **كما وردت حرفياً في السياق** (عربي).
- اعتمد فقط على السياق المعطى؛ إن لم تكفِ المعلومات قل بلغة عربية إنك لا تملك هذه المعلومة.
- لا تذكر بيانات مرضى أو حجوزات أخرى."""
        prompt = f"السياق:\n{context}\n\nسؤال المستخدم: {user_question}\nالإجابة بالعربية:"
        return self.generate(prompt, system=system, temperature=0.25, json_mode=False)
