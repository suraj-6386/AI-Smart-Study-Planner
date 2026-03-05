"""
config.py — Application Configuration
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).parent

class Config:
    SECRET_KEY                      = os.environ.get('SECRET_KEY', 'smart-study-planner-super-secret-key-2024')
    SQLALCHEMY_DATABASE_URI         = f"sqlite:///{BASE_DIR / 'study_planner.db'}"
    SQLALCHEMY_TRACK_MODIFICATIONS  = False
    WTF_CSRF_ENABLED                = True
