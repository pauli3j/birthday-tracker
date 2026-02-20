"""Authentication module for Birthday Tracker."""

import secrets
import functools
from flask import Blueprint, render_template, request, session, redirect, url_for, jsonify

from config import Config

auth_bp = Blueprint('auth', __name__)


def require_auth(f):
    """Decorator that enforces session cookie authentication."""
    @functools.wraps(f)
    def decorated(*args, **kwargs):
        if session.get('authenticated'):
            return f(*args, **kwargs)
        if request.path.startswith('/api/'):
            return jsonify({'error': 'Unauthorized', 'hint': 'Login via /login'}), 401
        return redirect(url_for('auth.login'))
    return decorated


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Session-based login page."""
    if session.get('authenticated'):
        return redirect(url_for('main.index'))
    error = None
    if request.method == 'POST':
        password = request.form.get('password', '')
        if secrets.compare_digest(password, Config.DASHBOARD_PASSWORD):
            session.permanent = True
            session['authenticated'] = True
            return redirect(url_for('main.index'))
        error = 'ACCESS DENIED - INVALID CREDENTIALS'
    return render_template('login.html', error=error)


@auth_bp.route('/logout')
def logout():
    """Clear session and redirect to login."""
    session.clear()
    return redirect(url_for('auth.login'))
