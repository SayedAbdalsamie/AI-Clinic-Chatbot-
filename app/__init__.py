"""
Flask application factory: RAG warmup, booking service, session state for multi-turn booking.
"""
import os
import logging

from flask import Flask

import config
from app.extensions import db
from app.services.rag_service import RAGService
from app.services.booking_service import BookingService
from app.services.llm_service import LLMService

log = logging.getLogger(__name__)


def create_app():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    app = Flask(
        __name__,
        template_folder=os.path.join(root, "templates"),
        static_folder=os.path.join(root, "static"),
    )
    app.config["SECRET_KEY"] = config.SECRET_KEY
    app.config["DEBUG"] = config.DEBUG
    app.config["SQLALCHEMY_DATABASE_URI"] = config.SQLALCHEMY_DATABASE_URI
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = config.SQLALCHEMY_TRACK_MODIFICATIONS

    db.init_app(app)

    app.rag = RAGService()
    app.booking = BookingService()
    app.llm = LLMService()
    # session_id -> {"partial": dict, "booking_active": bool} — متابعة الحجز متعدد الخطوات
    app.chat_sessions = {}

    def init_data():
        try:
            app.rag.load_or_build()
            app.booking.set_clinic_data(app.rag.get_clinic_data())
            log.info("RAG index ready; booking service linked to clinic data.")
        except Exception as e:
            log.exception("RAG init failed (will retry on first chat): %s", e)

    init_data()

    # تسجيل نموذج الجداول قبل create_all
    from app.models.booking_record import BookingRecord  # noqa: F401

    with app.app_context():
        os.makedirs(config.DATA_DIR, exist_ok=True)
        db.create_all()

    from app.routes import bp

    app.register_blueprint(bp)

    return app
