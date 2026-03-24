"""

تخزين الحجوزات في قاعدة بيانات (SQLite افتراضياً) + التحقق من المواعيد حسب clinic_data.json.

الخصوصية: واجهة الدردشة لا تعرض إلا عدد المنتظرين، لا قائمة الحجوزات.

"""

import re

from typing import Any, Dict, Optional, Tuple



from sqlalchemy import func



from app.extensions import db

from app.models.booking_model import Booking

from app.models.booking_record import BookingRecord

from app.utils.helpers import normalize_booking_weekday_ar



VALID_TIMES = {"18:00", "19:00", "20:00"}





def _norm_doctor_name(s: str) -> str:

    s = (s or "").strip().lower()

    s = re.sub(r"^د\.?\s*", "", s)

    s = re.sub(r"\s+", " ", s)

    return s





def _day_norm_for_slot(day_stored: str) -> str:

    return re.sub(r"\s+", "", (day_stored or "").lower())





class BookingService:

    """يحتاج تمرير db من Flask بعد init_app."""



    def __init__(self, clinic_data: Optional[Dict] = None):

        self._clinic_data = clinic_data or {}



    def set_clinic_data(self, data: Dict) -> None:

        self._clinic_data = data



    def _doctor_record(

        self, doctor_name: str, specialty_hint: str = ""

    ) -> Optional[Tuple[Dict, str]]:

        name_n = _norm_doctor_name(doctor_name)

        spec_hint = (specialty_hint or "").strip().lower()

        spec_hint_n = re.sub(r"\s+", "", spec_hint)



        exact = []

        fuzzy = []

        for spec in self._clinic_data.get("specialties", []):

            sn = spec.get("name", "")

            sn_low = sn.lower()

            sn_compact = re.sub(r"\s+", "", sn_low)

            for doc in spec.get("doctors", []):

                dn = doc.get("name", "")

                dn_n = _norm_doctor_name(dn)

                if dn_n == name_n or name_n == dn_n:

                    exact.append((doc, sn))

                elif name_n and (name_n in dn_n or dn_n in name_n):

                    if not spec_hint or spec_hint in sn_low or sn_low in spec_hint:

                        fuzzy.append((doc, sn))

                    elif spec_hint_n and (

                        spec_hint_n in sn_compact or sn_compact in spec_hint_n

                    ):

                        fuzzy.append((doc, sn))

        if len(exact) == 1:

            return exact[0]

        if exact:

            if spec_hint:

                for d, s in exact:

                    if spec_hint in s.lower() or s.lower() in spec_hint:

                        return d, s

            return exact[0]

        if len(fuzzy) == 1:

            return fuzzy[0]

        return None



    def validate_slot(

        self, doctor: str, day: str, time: str, specialty: str

    ) -> Tuple[bool, str]:

        rec = self._doctor_record(doctor, specialty)

        if not rec:

            return False, "الطبيب غير موجود. يرجى اختيار طبيب من قائمة العيادة."

        doc, spec_name = rec

        day_ar = normalize_booking_weekday_ar(day)

        if day_ar == "الجمعة" or (day or "").strip().lower() in ("friday", "fri"):

            return False, "العيادة مغلقة يوم الجمعة. اختر يوماً آخر."

        days = [str(d).strip() for d in doc.get("working_days", [])]

        if day_ar not in days:

            return (

                False,

                f"الدكتور غير متاح يوم {day_ar or day}. الأيام المتاحة: {', '.join(days)}.",

            )

        t = time.strip()

        if t not in VALID_TIMES:

            return (

                False,

                "أوقات الحجز المتاحة: 6 مساءً (18:00)، 7 مساءً (19:00)، 8 مساءً (20:00).",

            )

        wh = doc.get("working_hours", [])

        if wh and t not in wh:

            return False, f"هذا الطبيب لا يعمل في هذا الوقت. الأوقات: {', '.join(wh)}."

        return True, ""



    def add_booking(

        self,

        name: str,

        phone: str,

        age: int,

        specialty: str,

        doctor: str,

        day: str,

        time: str,

    ) -> Tuple[Optional[Booking], int, str]:

        ok, err = self.validate_slot(doctor, day, time, specialty)

        if not ok:

            return None, 0, err

        doc_rec, spec_name = self._doctor_record(doctor, specialty)

        doc_name = doc_rec["name"]

        canon_spec = spec_name or specialty.strip()

        day_ar = normalize_booking_weekday_ar(day)

        days = [str(d).strip() for d in doc_rec.get("working_days", [])]

        if day_ar in days:

            day_stored = day_ar

        else:

            day_stored = day_ar or str(day).strip()



        d_norm = _norm_doctor_name(doc_name)

        dn_slot = _day_norm_for_slot(day_stored)

        t_slot = time.strip()



        patients_before = (

            db.session.query(func.count(BookingRecord.id))

            .filter(

                BookingRecord.doctor_norm == d_norm,

                BookingRecord.day_norm == dn_slot,

                BookingRecord.time == t_slot,

            )

            .scalar()

        )

        patients_before = int(patients_before or 0)



        public_id = BookingRecord.new_public_id()

        row = BookingRecord(

            public_id=public_id,

            name=name.strip(),

            phone=phone.strip(),

            age=int(age),

            specialty=canon_spec,

            doctor=doc_name,

            day=day_stored,

            time=t_slot,

            doctor_norm=d_norm,

            day_norm=dn_slot,

        )

        db.session.add(row)

        try:

            db.session.commit()

        except Exception:

            db.session.rollback()

            return None, 0, "تعذّر حفظ الحجز. حاول مرة أخرى."



        b = Booking(

            id=public_id,

            name=name.strip(),

            phone=phone.strip(),

            age=int(age),

            specialty=canon_spec,

            doctor=doc_name,

            day=day_stored,

            time=t_slot,

            created_at=row.created_at,

        )

        return b, patients_before, ""


