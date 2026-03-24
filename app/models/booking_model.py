"""
Booking domain model: structured appointment data.
Privacy: this model is never serialized to other users; only queue count is exposed.
"""
from dataclasses import dataclass, field
from datetime import datetime
import uuid


@dataclass
class Booking:
    """سجل موعد واحد (يُعاد بناؤه من قاعدة البيانات بعد الحفظ)."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    phone: str = ""
    age: int = 0
    specialty: str = ""
    doctor: str = ""
    day: str = ""
    time: str = ""  # HH:MM (24h), aligned with clinic_data working_hours
    created_at: datetime = field(default_factory=datetime.utcnow)

    def slot_key(self) -> tuple:
        """Unique queue bucket: same doctor + calendar day + time slot."""
        return (self.doctor.strip().lower(), self.day.strip().lower(), self.time.strip())
