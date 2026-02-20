"""Main blueprint for dashboard and overview pages."""

from flask import Blueprint, render_template, jsonify
from datetime import date

from app.auth import require_auth
from app.services import birthday_service, friends_service

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
@require_auth
def index():
    """Dashboard homepage."""
    todays = birthday_service.get_todays_birthdays()
    upcoming = birthday_service.get_upcoming_birthdays(days=30)
    stats = birthday_service.get_birthday_stats()
    research_queue = friends_service.get_research_queue(limit=5)

    return render_template('dashboard.html',
                           todays=todays,
                           upcoming=upcoming,
                           stats=stats,
                           research_queue=research_queue)


@main_bp.route('/calendar')
@require_auth
def calendar():
    """Calendar view of birthdays."""
    from flask import request

    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)

    calendar_data = birthday_service.get_birthday_calendar(year, month)
    return render_template('calendar.html', calendar=calendar_data)


# === API Endpoints ===

@main_bp.route('/api/dashboard')
@require_auth
def api_dashboard():
    """Dashboard data API."""
    todays = birthday_service.get_todays_birthdays()
    upcoming = birthday_service.get_upcoming_birthdays(days=7)
    stats = birthday_service.get_birthday_stats()

    return jsonify({
        'today': {
            'date': date.today().isoformat(),
            'birthdays': todays
        },
        'upcoming': upcoming,
        'stats': stats
    })


@main_bp.route('/api/birthdays')
@require_auth
def api_birthdays():
    """Upcoming birthdays API."""
    from flask import request

    days = request.args.get('days', 30, type=int)
    include_today = request.args.get('include_today', 'true').lower() == 'true'

    birthdays = birthday_service.get_upcoming_birthdays(days=days, include_today=include_today)
    return jsonify({
        'birthdays': birthdays,
        'count': len(birthdays),
        'days_ahead': days
    })


@main_bp.route('/api/birthdays/today')
@require_auth
def api_todays_birthdays():
    """Today's birthdays API."""
    birthdays = birthday_service.get_todays_birthdays()
    return jsonify({
        'date': date.today().isoformat(),
        'birthdays': birthdays,
        'count': len(birthdays)
    })


@main_bp.route('/api/birthdays/calendar')
@require_auth
def api_calendar():
    """Calendar data API."""
    from flask import request

    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)

    calendar_data = birthday_service.get_birthday_calendar(year, month)
    return jsonify(calendar_data)


@main_bp.route('/api/stats')
@require_auth
def api_stats():
    """Birthday statistics API."""
    stats = birthday_service.get_birthday_stats()
    return jsonify(stats)
