"""Email service for birthday reminders."""

from __future__ import annotations

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, date
from typing import Optional, List

from config import Config


def send_birthday_reminder(
    friend_name: str,
    birthday: str,
    days_until: int,
    age: int = None,
    notes: str = None,
    recipient: str = None
) -> dict:
    """Send a birthday reminder email.

    Args:
        friend_name: Friend's name
        birthday: Birthday string
        days_until: Days until the birthday
        age: Age they will be (if known)
        notes: Additional notes about the friend
        recipient: Email recipient (default from config)

    Returns:
        dict with status and any error message
    """
    if not Config.GMAIL_USER or not Config.GMAIL_APP_PASSWORD:
        return {'status': 'error', 'message': 'Gmail credentials not configured'}

    recipient = recipient or Config.REMINDER_RECIPIENT
    if not recipient:
        return {'status': 'error', 'message': 'No recipient configured'}

    # Build subject
    if days_until == 0:
        subject = f"[BIRTHDAY TODAY] {friend_name}"
        when_text = "TODAY"
    elif days_until == 1:
        subject = f"[BIRTHDAY TOMORROW] {friend_name}"
        when_text = "TOMORROW"
    else:
        subject = f"[BIRTHDAY in {days_until} days] {friend_name}"
        when_text = f"in {days_until} days"

    # Build 90s hacker-themed HTML body
    age_text = f"Turning {age}" if age else "Age unknown"

    html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{
            background-color: #000;
            color: #00ff00;
            font-family: 'Courier New', monospace;
            padding: 20px;
        }}
        .container {{
            max-width: 600px;
            margin: 0 auto;
            border: 2px solid #00ff00;
            padding: 20px;
            background-color: #0a0a0a;
        }}
        .header {{
            text-align: center;
            border-bottom: 1px solid #00ff00;
            padding-bottom: 15px;
            margin-bottom: 20px;
        }}
        .header h1 {{
            color: #00ff00;
            text-shadow: 0 0 10px #00ff00;
            margin: 0;
        }}
        .alert-box {{
            background-color: #001100;
            border: 1px solid #00ff00;
            padding: 15px;
            margin: 15px 0;
        }}
        .countdown {{
            font-size: 24px;
            color: #ffff00;
            text-align: center;
            padding: 10px;
            animation: blink 1s infinite;
        }}
        .info-row {{
            display: flex;
            justify-content: space-between;
            padding: 5px 0;
            border-bottom: 1px dashed #004400;
        }}
        .label {{ color: #008800; }}
        .value {{ color: #00ff00; }}
        .notes {{
            background-color: #000800;
            padding: 10px;
            margin-top: 15px;
            border-left: 3px solid #00ff00;
        }}
        .footer {{
            text-align: center;
            margin-top: 20px;
            color: #006600;
            font-size: 12px;
        }}
        .ascii-art {{
            color: #00ff00;
            font-size: 10px;
            line-height: 1;
            text-align: center;
            margin: 10px 0;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <pre class="ascii-art">
 ____  ___ ____ _____ _   _ ____    _ __   __
| __ )|_ _|  _ \\_   _| | | |  _ \\  / \\\\ \\ / /
|  _ \\ | || |_) || | | |_| | | | |/ _ \\\\ V /
| |_) || ||  _ < | | |  _  | |_| / ___ \\| |
|____/___|_| \\_\\|_| |_| |_|____/_/   \\_\\_|
            </pre>
            <h1>BIRTHDAY ALERT</h1>
        </div>

        <div class="countdown">
            :: {when_text.upper()} ::
        </div>

        <div class="alert-box">
            <div class="info-row">
                <span class="label">SUBJECT:</span>
                <span class="value">{friend_name}</span>
            </div>
            <div class="info-row">
                <span class="label">DATE:</span>
                <span class="value">{birthday}</span>
            </div>
            <div class="info-row">
                <span class="label">STATUS:</span>
                <span class="value">{age_text}</span>
            </div>
        </div>

        {'<div class="notes"><span class="label">INTEL:</span> ' + notes + '</div>' if notes else ''}

        <div class="footer">
            [AUTOMATED TRANSMISSION FROM BIRTHDAY-TRACKER v1.0]<br>
            {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} UTC
        </div>
    </div>
</body>
</html>
"""

    # Plain text fallback
    text_body = f"""
=== BIRTHDAY ALERT ===

{when_text.upper()}: {friend_name}
Date: {birthday}
{age_text}

{'Notes: ' + notes if notes else ''}

---
Sent by Birthday Tracker
{datetime.now().isoformat()}
"""

    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = Config.GMAIL_USER
        msg['To'] = recipient

        msg.attach(MIMEText(text_body, 'plain'))
        msg.attach(MIMEText(html_body, 'html'))

        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(Config.GMAIL_USER, Config.GMAIL_APP_PASSWORD)
            server.send_message(msg)

        return {'status': 'sent', 'recipient': recipient}

    except smtplib.SMTPAuthenticationError:
        return {'status': 'error', 'message': 'Gmail authentication failed. Check app password.'}
    except Exception as e:
        return {'status': 'error', 'message': str(e)}


def send_test_email(recipient: str = None) -> dict:
    """Send a test email to verify configuration.

    Args:
        recipient: Email recipient (default from config)

    Returns:
        dict with status
    """
    return send_birthday_reminder(
        friend_name="Test Friend",
        birthday="01-01",
        days_until=7,
        age=None,
        notes="This is a test email to verify your birthday reminder configuration.",
        recipient=recipient
    )


def check_and_send_reminders() -> dict:
    """Check for upcoming birthdays and send reminders.

    Called by scheduler daily.

    Returns:
        dict with summary of sent reminders
    """
    from app import get_db
    from app.services.birthday_service import days_until_birthday, calculate_age

    if not Config.GMAIL_USER or not Config.GMAIL_APP_PASSWORD:
        return {'status': 'skipped', 'message': 'Email not configured'}

    conn = get_db()
    try:
        # Get friends with reminders enabled
        rows = conn.execute(
            """SELECT f.*, r.days_before, r.last_sent, r.id as reminder_id
               FROM friends f
               JOIN reminders r ON f.id = r.friend_id
               WHERE r.enabled = 1
               AND f.birthday IS NOT NULL
               AND f.confidence != 'unknown'"""
        ).fetchall()

        sent = []
        errors = []
        skipped = []

        today = date.today()

        for row in rows:
            friend = dict(row)
            days = days_until_birthday(friend['birthday'])

            if days is None:
                continue

            # Check if we should send reminder
            if days > friend['days_before']:
                continue

            # Check if already sent today
            if friend['last_sent']:
                last_sent = datetime.fromisoformat(friend['last_sent']).date()
                if last_sent == today:
                    skipped.append(friend['name'])
                    continue

            # Send reminder
            age = calculate_age(friend['birthday'], friend.get('birth_year'))
            result = send_birthday_reminder(
                friend_name=friend['name'],
                birthday=friend['birthday'],
                days_until=days,
                age=age + 1 if age else None,  # Age they will be
                notes=friend.get('notes')
            )

            if result['status'] == 'sent':
                sent.append(friend['name'])
                # Update last_sent
                conn.execute(
                    "UPDATE reminders SET last_sent = ? WHERE id = ?",
                    (datetime.now().isoformat(), friend['reminder_id'])
                )
                # Log to history
                conn.execute(
                    """INSERT INTO reminder_history (friend_id, sent_at, recipient, subject, status)
                       VALUES (?, ?, ?, ?, 'sent')""",
                    (friend['id'], datetime.now().isoformat(),
                     Config.REMINDER_RECIPIENT, f"Birthday: {friend['name']}")
                )
            else:
                errors.append({'name': friend['name'], 'error': result.get('message')})
                conn.execute(
                    """INSERT INTO reminder_history (friend_id, sent_at, recipient, status, error_message)
                       VALUES (?, ?, ?, 'failed', ?)""",
                    (friend['id'], datetime.now().isoformat(),
                     Config.REMINDER_RECIPIENT, result.get('message'))
                )

        conn.commit()

        return {
            'status': 'completed',
            'sent': sent,
            'errors': errors,
            'skipped': skipped,
            'timestamp': datetime.now().isoformat()
        }

    finally:
        conn.close()


# === Reminder Management ===

def get_reminder(friend_id: int) -> Optional[dict]:
    """Get reminder settings for a friend."""
    from app import get_db

    conn = get_db()
    try:
        row = conn.execute(
            "SELECT * FROM reminders WHERE friend_id = ?",
            (friend_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def update_reminder(friend_id: int, days_before: int = None, enabled: bool = None) -> bool:
    """Update reminder settings."""
    from app import get_db

    updates = []
    params = []

    if days_before is not None:
        updates.append("days_before = ?")
        params.append(days_before)

    if enabled is not None:
        updates.append("enabled = ?")
        params.append(1 if enabled else 0)

    if not updates:
        return False

    params.append(friend_id)
    conn = get_db()
    try:
        # Ensure reminder exists
        existing = conn.execute(
            "SELECT id FROM reminders WHERE friend_id = ?", (friend_id,)
        ).fetchone()

        if existing:
            affected = conn.execute(
                f"UPDATE reminders SET {', '.join(updates)} WHERE friend_id = ?",
                params
            ).rowcount
        else:
            conn.execute(
                "INSERT INTO reminders (friend_id, days_before, enabled) VALUES (?, ?, ?)",
                (friend_id, days_before or 7, 1 if enabled else 0)
            )
            affected = 1

        conn.commit()
        return affected > 0
    finally:
        conn.close()


def get_reminder_history(friend_id: int = None, limit: int = 50) -> List[dict]:
    """Get reminder send history."""
    from app import get_db

    conn = get_db()
    try:
        query = """SELECT rh.*, f.name as friend_name
                   FROM reminder_history rh
                   JOIN friends f ON rh.friend_id = f.id
                   WHERE 1=1"""
        params = []

        if friend_id:
            query += " AND rh.friend_id = ?"
            params.append(friend_id)

        query += " ORDER BY rh.sent_at DESC LIMIT ?"
        params.append(limit)

        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()
