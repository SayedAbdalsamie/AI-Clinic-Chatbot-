"""
Email confirmation after booking. Uses SMTP when configured; otherwise logs (mock).
"""
import logging
import smtplib
from email.mime.text import MIMEText

from config import (
    EMAIL_FROM,
    EMAIL_MOCK,
    SMTP_HOST,
    SMTP_PASSWORD,
    SMTP_PORT,
    SMTP_USER,
)

log = logging.getLogger(__name__)


def send_booking_confirmation(
    to_email: str,
    patient_name: str,
    doctor: str,
    day: str,
    time_slot: str,
    queue_before: int,
    clinic_name: str = "عيادة سمارت كير",
) -> bool:
    """
    Send confirmation. If EMAIL_MOCK=1 or no SMTP, only log (privacy-safe log: no phone).
    """
    body = (
        f"Dear {patient_name},\n\n"
        f"Your appointment is confirmed.\n"
        f"Doctor: {doctor}\nDay: {day}\nTime: {time_slot}\n"
        f"Patients before you in this slot: {queue_before}\n\n"
        f"{clinic_name}"
    )
    if EMAIL_MOCK or not SMTP_HOST or not to_email:
        log.info(
            "[EMAIL MOCK] Booking confirmation would be sent. "
            "Doctor=%s day=%s time=%s queue_before=%s",
            doctor,
            day,
            time_slot,
            queue_before,
        )
        return True
    try:
        msg = MIMEText(body, "plain", "utf-8")
        msg["Subject"] = f"{clinic_name} — تأكيد موعد"
        msg["From"] = EMAIL_FROM
        msg["To"] = to_email
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as s:
            s.starttls()
            if SMTP_USER:
                s.login(SMTP_USER, SMTP_PASSWORD)
            s.sendmail(EMAIL_FROM, [to_email], msg.as_string())
        return True
    except Exception as e:
        log.exception("Email send failed: %s", e)
        return False
