"""Configuration for Birthday Tracker."""

import os
import secrets
from pathlib import Path
from datetime import timedelta

BASE_DIR = Path(__file__).parent
ENV_FILE = BASE_DIR / '.env'
DATA_DIR = Path(os.environ.get('DATA_DIR', str(BASE_DIR / 'data')))


def _load_env_var(name):
    """Load a variable from the environment or .env file."""
    val = os.environ.get(name)
    if val:
        return val
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            if line.startswith(f'{name}='):
                return line.split('=', 1)[1].strip()
    return None


def _load_or_create(name, generator=None):
    """Load a config value from env/.env, or generate and persist it."""
    val = _load_env_var(name)
    if val:
        return val
    val = generator() if generator else secrets.token_hex(32)
    with open(ENV_FILE, 'a') as f:
        f.write(f'{name}={val}\n')
    print(f'[CONFIG] Generated new {name} - saved to {ENV_FILE}')
    return val


class Config:
    """Application configuration."""

    # Security
    SECRET_KEY = _load_or_create('FLASK_SECRET_KEY')
    DASHBOARD_PASSWORD = _load_or_create('DASHBOARD_PASSWORD', lambda: secrets.token_urlsafe(16))

    # Session
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)

    # Paths
    DATA_DIR = DATA_DIR
    DB_PATH = DATA_DIR / 'birthdays.db'

    # Email (Gmail SMTP)
    GMAIL_USER = _load_env_var('GMAIL_USER') or ''
    GMAIL_APP_PASSWORD = _load_env_var('GMAIL_APP_PASSWORD') or ''
    REMINDER_RECIPIENT = _load_env_var('REMINDER_RECIPIENT') or ''
    REMINDER_DAYS_BEFORE = int(_load_env_var('REMINDER_DAYS_BEFORE') or '7')

    # OSINT
    SHERLOCK_TIMEOUT = 120  # seconds
    SHERLOCK_ENABLED = True

    # Rate limiting
    RATELIMIT_DEFAULT = "200 per day, 50 per hour"
    RATELIMIT_STORAGE_URL = "memory://"
    RATELIMIT_HEADERS_ENABLED = True
