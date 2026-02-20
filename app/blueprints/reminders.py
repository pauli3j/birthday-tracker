"""Reminders blueprint for email reminder management."""

from flask import Blueprint, render_template, request, jsonify

from app.auth import require_auth
from app.services import email_service
from config import Config

reminders_bp = Blueprint('reminders', __name__)


# === Web Pages ===

@reminders_bp.route('/')
@require_auth
def reminders_page():
    """Reminders settings page."""
    history = email_service.get_reminder_history(limit=20)

    email_configured = bool(Config.GMAIL_USER and Config.GMAIL_APP_PASSWORD)

    return render_template('reminders.html',
                           history=history,
                           email_configured=email_configured,
                           gmail_user=Config.GMAIL_USER,
                           recipient=Config.REMINDER_RECIPIENT)


# === API Endpoints ===

@reminders_bp.route('/api/reminders/<int:friend_id>', methods=['GET'])
@require_auth
def api_get_reminder(friend_id):
    """Get reminder settings for a friend."""
    reminder = email_service.get_reminder(friend_id)
    if not reminder:
        return jsonify({'error': 'Reminder not found'}), 404
    return jsonify(reminder)


@reminders_bp.route('/api/reminders/<int:friend_id>', methods=['PUT'])
@require_auth
def api_update_reminder(friend_id):
    """Update reminder settings for a friend."""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    days_before = data.get('days_before')
    enabled = data.get('enabled')

    if days_before is not None and (days_before < 0 or days_before > 365):
        return jsonify({'error': 'days_before must be between 0 and 365'}), 400

    success = email_service.update_reminder(
        friend_id=friend_id,
        days_before=days_before,
        enabled=enabled
    )

    if not success:
        return jsonify({'error': 'Failed to update reminder'}), 500

    return jsonify({'message': 'Reminder updated'})


@reminders_bp.route('/api/reminders/test', methods=['POST'])
@require_auth
def api_test_reminder():
    """Send a test reminder email."""
    data = request.get_json() or {}
    recipient = data.get('recipient')

    result = email_service.send_test_email(recipient)

    if result['status'] == 'sent':
        return jsonify({
            'message': 'Test email sent',
            'recipient': result.get('recipient')
        })
    else:
        return jsonify({
            'error': result.get('message', 'Failed to send test email')
        }), 500


@reminders_bp.route('/api/reminders/check', methods=['POST'])
@require_auth
def api_check_reminders():
    """Manually trigger reminder check."""
    result = email_service.check_and_send_reminders()
    return jsonify(result)


@reminders_bp.route('/api/reminders/history', methods=['GET'])
@require_auth
def api_reminder_history():
    """Get reminder send history."""
    friend_id = request.args.get('friend_id', type=int)
    limit = request.args.get('limit', 50, type=int)

    history = email_service.get_reminder_history(friend_id=friend_id, limit=limit)
    return jsonify({'history': history, 'count': len(history)})


@reminders_bp.route('/api/reminders/config', methods=['GET'])
@require_auth
def api_reminder_config():
    """Get current email configuration status."""
    return jsonify({
        'configured': bool(Config.GMAIL_USER and Config.GMAIL_APP_PASSWORD),
        'gmail_user': Config.GMAIL_USER if Config.GMAIL_USER else None,
        'recipient': Config.REMINDER_RECIPIENT if Config.REMINDER_RECIPIENT else None,
        'default_days_before': Config.REMINDER_DAYS_BEFORE
    })
