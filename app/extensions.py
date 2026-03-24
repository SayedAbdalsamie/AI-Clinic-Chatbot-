"""
امتدادات Flask (قاعدة البيانات). يُستورد `db` من هنا لتجنب دورات استيراد.
"""
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
