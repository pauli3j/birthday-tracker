"""Flask application factory for Birthday Tracker."""

import sqlite3
from flask import Flask, jsonify
from pathlib import Path

from config import Config


def get_db():
    """Get a new database connection (thread-safe, one per call)."""
    Config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(Config.DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """Initialize database schema."""
    conn = get_db()
    conn.executescript('''
        -- Friends table (core profiles)
        CREATE TABLE IF NOT EXISTS friends (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            nickname TEXT,
            photo_url TEXT,
            birthday TEXT,  -- ISO format YYYY-MM-DD or MM-DD (year unknown)
            birth_year INTEGER,  -- NULL if unknown
            confidence TEXT DEFAULT 'unknown',  -- confirmed, likely, uncertain, unknown
            notes TEXT,
            research_priority INTEGER DEFAULT 0,  -- 0=none, 1=low, 2=medium, 3=high
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        -- Contacts (phone numbers, emails)
        CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            friend_id INTEGER NOT NULL,
            contact_type TEXT NOT NULL,  -- phone, email
            value TEXT NOT NULL,
            label TEXT,  -- mobile, work, personal, etc.
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (friend_id) REFERENCES friends(id) ON DELETE CASCADE
        );

        -- Social media links
        CREATE TABLE IF NOT EXISTS social_links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            friend_id INTEGER NOT NULL,
            platform TEXT NOT NULL,  -- instagram, twitter, facebook, linkedin, tiktok, etc.
            username TEXT,
            profile_url TEXT,
            verified INTEGER DEFAULT 0,  -- 0=unverified, 1=verified
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (friend_id) REFERENCES friends(id) ON DELETE CASCADE
        );

        -- OSINT research results
        CREATE TABLE IF NOT EXISTS osint_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            friend_id INTEGER NOT NULL,
            source TEXT NOT NULL,  -- sherlock, google_dork, manual, etc.
            result_type TEXT NOT NULL,  -- username_found, birthday_hint, profile_link, etc.
            data TEXT NOT NULL,  -- JSON or plain text result
            source_url TEXT,
            confidence INTEGER DEFAULT 50,  -- 0-100 confidence score
            reviewed INTEGER DEFAULT 0,  -- 0=pending, 1=reviewed
            useful INTEGER DEFAULT 0,  -- 0=unknown, 1=useful, -1=not useful
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (friend_id) REFERENCES friends(id) ON DELETE CASCADE
        );

        -- OSINT job tracking (async tasks)
        CREATE TABLE IF NOT EXISTS osint_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            friend_id INTEGER NOT NULL,
            job_type TEXT NOT NULL,  -- sherlock, dork_search, etc.
            status TEXT DEFAULT 'pending',  -- pending, running, completed, failed
            started_at TEXT,
            completed_at TEXT,
            result_count INTEGER DEFAULT 0,
            error_message TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (friend_id) REFERENCES friends(id) ON DELETE CASCADE
        );

        -- Email reminders configuration
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            friend_id INTEGER NOT NULL,
            days_before INTEGER DEFAULT 7,  -- days before birthday to send reminder
            enabled INTEGER DEFAULT 1,
            last_sent TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (friend_id) REFERENCES friends(id) ON DELETE CASCADE
        );

        -- Reminder history
        CREATE TABLE IF NOT EXISTS reminder_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            friend_id INTEGER NOT NULL,
            sent_at TEXT NOT NULL,
            recipient TEXT NOT NULL,
            subject TEXT,
            status TEXT DEFAULT 'sent',  -- sent, failed
            error_message TEXT,
            FOREIGN KEY (friend_id) REFERENCES friends(id) ON DELETE CASCADE
        );

        -- Create indexes
        CREATE INDEX IF NOT EXISTS idx_friends_birthday ON friends(birthday);
        CREATE INDEX IF NOT EXISTS idx_contacts_friend ON contacts(friend_id);
        CREATE INDEX IF NOT EXISTS idx_social_friend ON social_links(friend_id);
        CREATE INDEX IF NOT EXISTS idx_osint_friend ON osint_results(friend_id);
        CREATE INDEX IF NOT EXISTS idx_osint_jobs_friend ON osint_jobs(friend_id);
        CREATE INDEX IF NOT EXISTS idx_reminders_friend ON reminders(friend_id);
    ''')
    conn.close()
    print('[DB] Database initialized')


def create_app(config_class=Config):
    """Create and configure the Flask application."""
    app = Flask(__name__,
                template_folder='templates',
                static_folder='static')

    # Load configuration
    app.config.from_object(config_class)
    app.secret_key = config_class.SECRET_KEY

    # Initialize database
    with app.app_context():
        init_db()

    # Initialize rate limiter
    try:
        from flask_limiter import Limiter
        from flask_limiter.util import get_remote_address

        limiter = Limiter(
            get_remote_address,
            app=app,
            default_limits=[config_class.RATELIMIT_DEFAULT],
            storage_uri=config_class.RATELIMIT_STORAGE_URL,
            headers_enabled=config_class.RATELIMIT_HEADERS_ENABLED
        )
        app.limiter = limiter
        print('[LIMITER] Rate limiting enabled')
    except ImportError:
        print('[LIMITER] Flask-Limiter not installed, skipping')
        app.limiter = None

    # Register blueprints
    from app.blueprints.main import main_bp
    from app.blueprints.friends import friends_bp
    from app.blueprints.osint import osint_bp
    from app.blueprints.reminders import reminders_bp
    from app.auth import auth_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(friends_bp, url_prefix='/friends')
    app.register_blueprint(osint_bp, url_prefix='/osint')
    app.register_blueprint(reminders_bp, url_prefix='/reminders')

    # Health check (no auth required)
    @app.route('/api/health')
    def api_health():
        from datetime import datetime
        return jsonify({
            'status': 'operational',
            'service': 'birthday-tracker',
            'version': '1.0',
            'timestamp': datetime.now().isoformat()
        })

    return app
