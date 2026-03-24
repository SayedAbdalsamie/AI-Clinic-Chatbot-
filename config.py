"""
Application configuration: paths, Google Gemini, Flask, optional email.
لا تخزّن GEMINI_API_KEY في الملفات — استخدم متغير البيئة أو ملف .env (غير مرفوع لـ Git).
"""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

# Base directory (clinic-chatbot root)
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# Data paths
DATA_DIR = os.path.join(BASE_DIR, "data")
CLINIC_DATA_PATH = os.path.join(DATA_DIR, "clinic_data.json")
FAISS_INDEX_DIR = os.path.join(DATA_DIR, "faiss_index")

# قاعدة بيانات الحجوزات (SQLite ملف واحد — أو PostgreSQL عبر DATABASE_URL)
_bookings_db_path = os.path.abspath(os.path.join(DATA_DIR, "bookings.db"))
_default_sqlite = "sqlite:///" + _bookings_db_path.replace("\\", "/")
SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", _default_sqlite)
SQLALCHEMY_TRACK_MODIFICATIONS = False

# Google Gemini (Generative Language API)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3-flash-preview")

# Flask
SECRET_KEY = os.environ.get("SECRET_KEY", "clinic-chatbot-dev-change-in-production")
DEBUG = os.environ.get("FLASK_DEBUG", "0") == "1"

# Email (optional; mock if unset)
SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
EMAIL_FROM = os.environ.get("EMAIL_FROM", "noreply@smartcare.example")
EMAIL_MOCK = os.environ.get("EMAIL_MOCK", "1") != "0"

# RAG
RAG_TOP_K = int(os.environ.get("RAG_TOP_K", "5"))
EMBEDDING_MODEL = os.environ.get(
    "EMBEDDING_MODEL",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
)
