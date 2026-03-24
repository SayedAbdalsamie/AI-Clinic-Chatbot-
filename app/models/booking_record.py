"""
جدول الحجوزات في قاعدة البيانات (SQLite افتراضياً).
لا تُعرَض بيانات المرضى عبر واجهة الدردشة — التخزين للتشغيل والتدقيق الداخلي فقط.
"""
from datetime import datetime
import uuid

from sqlalchemy import Index

from app.extensions import db


class BookingRecord(db.Model):
    __tablename__ = "bookings"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    public_id = db.Column(db.String(36), unique=True, nullable=False, index=True)
    name = db.Column(db.String(512), nullable=False)
    phone = db.Column(db.String(64), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    specialty = db.Column(db.String(255), nullable=False)
    doctor = db.Column(db.String(255), nullable=False)
    day = db.Column(db.String(64), nullable=False)
    time = db.Column(db.String(16), nullable=False)
    doctor_norm = db.Column(db.String(255), nullable=False)
    day_norm = db.Column(db.String(64), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (Index("ix_bookings_slot", "doctor_norm", "day_norm", "time"),)

    @staticmethod
    def new_public_id() -> str:
        return str(uuid.uuid4())
