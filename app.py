#!/usr/bin/env python3
"""Birthday Tracker - Main entry point."""

import atexit
from app import create_app
from config import Config

app = create_app()

# Initialize APScheduler for background tasks
scheduler = None


def init_scheduler():
    """Initialize the background scheduler for birthday reminders."""
    global scheduler

    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.triggers.cron import CronTrigger

        scheduler = BackgroundScheduler()

        # Daily birthday check at 8 AM
        scheduler.add_job(
            func=check_birthdays_job,
            trigger=CronTrigger(hour=8, minute=0),
            id='daily_birthday_check',
            name='Daily birthday reminder check',
            replace_existing=True
        )

        scheduler.start()
        print('[SCHEDULER] APScheduler started - daily reminders at 8 AM')

        # Shut down the scheduler when the app exits
        atexit.register(lambda: scheduler.shutdown())

    except ImportError:
        print('[SCHEDULER] APScheduler not installed, reminders disabled')


def check_birthdays_job():
    """Job function for checking birthdays and sending reminders."""
    with app.app_context():
        from app.services import email_service
        result = email_service.check_and_send_reminders()
        print(f'[SCHEDULER] Birthday check completed: {result}')


# Initialize scheduler on import (not in debug mode to avoid double execution)
import os
if os.environ.get('FLASK_ENV') != 'development' or os.environ.get('WERKZEUG_RUN_MAIN') == 'true':
    init_scheduler()


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='Birthday Tracker')
    parser.add_argument('--host', default='0.0.0.0', help='Host to bind to')
    parser.add_argument('--port', type=int, default=8081, help='Port to bind to')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    args = parser.parse_args()

    print(f'''
    ╔═══════════════════════════════════════════════════════════╗
    ║           BIRTHDAY TRACKER v1.0                           ║
    ║           OSINT-Assisted Birthday Research                ║
    ╠═══════════════════════════════════════════════════════════╣
    ║  URL: http://{args.host}:{args.port}                               ║
    ║  Password: Check .env file                                ║
    ╚═══════════════════════════════════════════════════════════╝
    ''')

    app.run(host=args.host, port=args.port, debug=args.debug)
