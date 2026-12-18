"""Configuration loaded from environment variables / .env file."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')


def env(name, default=None):
    """Read an environment variable, raising if a required one is missing."""
    value = os.environ.get(name)
    if value is None or value == '':
        if default is not None:
            return default
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


class Config:
    SECRET_KEY = env('SECRET_KEY')
    DATABASE_PATH = env('DATABASE_PATH', str(BASE_DIR / 'instance' / 'app.db'))
    SQLALCHEMY_DATABASE_URI = DATABASE_PATH  # unused, kept for clarity

    # Email / SMTP configuration (Gmail App Password)
    SMTP_HOST = env('SMTP_HOST', 'smtp.gmail.com')
    SMTP_PORT = int(env('SMTP_PORT', '587'))
    SMTP_USER = os.getenv('SMTP_USER', '')
    SMTP_APP_PASSWORD = os.getenv('SMTP_APP_PASSWORD', '')
    SMTP_FROM = os.getenv('SMTP_FROM', '')

    # Flask-WTF / Flask-Limiter
    WTF_CSRF_ENABLED = os.getenv('WTF_CSRF_ENABLED', 'true').lower() not in ('false', '0', 'no')
    RATELIMIT_ENABLED = os.getenv('RATELIMIT_ENABLED', 'true').lower() not in ('false', '0', 'no')
    RATELIMIT_STORAGE_URI = os.getenv('RATELIMIT_STORAGE_URI', 'memory://')

    # Flask-Login
    LOGIN_DISABLED = os.getenv('LOGIN_DISABLED', 'false').lower() in ('true', '1', 'yes')

    # Application
    BASE_DIR = BASE_DIR
    MAX_OTP_ATTEMPTS = 5
    OTP_EXPIRY_MINUTES = 5
    PENDING_REGISTRATION_EXPIRY_MINUTES = 60

    # Session cookie hardening (secure defaults; override via env for production behind HTTPS)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = os.getenv('SESSION_COOKIE_SECURE', 'false').lower() in ('true', '1', 'yes')
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = 'Lax'
    REMEMBER_COOKIE_SECURE = os.getenv('REMEMBER_COOKIE_SECURE', 'false').lower() in ('true', '1', 'yes')

    @staticmethod
    def smtp_configured() -> bool:
        """Return True if SMTP user and app password are present (presence only).

        No credential values are returned or logged.
        """
        return bool(Config.SMTP_USER and Config.SMTP_APP_PASSWORD)
