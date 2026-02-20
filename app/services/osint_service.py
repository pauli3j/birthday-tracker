"""OSINT service for birthday research assistance."""

from __future__ import annotations

import json
import subprocess
import threading
from datetime import datetime
from typing import Optional, List
from pathlib import Path

from config import Config


# === Sherlock Integration ===

def run_sherlock(username: str, friend_id: int = None, timeout: int = None) -> dict:
    """Run Sherlock to find usernames across platforms.

    Note: Sherlock finds where usernames exist, NOT birthdays.
    This helps gather social media links for manual research.

    Args:
        username: Username to search
        friend_id: Optional friend ID to associate results
        timeout: Timeout in seconds (default from config)

    Returns:
        dict with status and results
    """
    if timeout is None:
        timeout = Config.SHERLOCK_TIMEOUT

    if not Config.SHERLOCK_ENABLED:
        return {'status': 'disabled', 'message': 'Sherlock is disabled in config'}

    # Check if sherlock is available
    try:
        result = subprocess.run(
            ['which', 'sherlock'],
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            return {'status': 'error', 'message': 'Sherlock not installed'}
    except Exception as e:
        return {'status': 'error', 'message': str(e)}

    # Create job record if friend_id provided
    job_id = None
    if friend_id:
        job_id = _create_osint_job(friend_id, 'sherlock')
        _update_osint_job(job_id, status='running')

    try:
        # Run sherlock with JSON output
        result = subprocess.run(
            ['sherlock', username, '--json', '-'],
            capture_output=True,
            text=True,
            timeout=timeout
        )

        # Parse results
        found_sites = []
        if result.stdout:
            try:
                sherlock_data = json.loads(result.stdout)
                for site, data in sherlock_data.items():
                    if data.get('status') == 'Claimed':
                        found_sites.append({
                            'platform': site.lower(),
                            'url': data.get('url_user', ''),
                            'username': username
                        })
            except json.JSONDecodeError:
                # Fallback: parse text output
                for line in result.stdout.split('\n'):
                    if 'http' in line:
                        found_sites.append({'url': line.strip(), 'username': username})

        # Store results
        if friend_id:
            for site in found_sites:
                log_osint_result(
                    friend_id=friend_id,
                    source='sherlock',
                    result_type='profile_link',
                    data=json.dumps(site),
                    source_url=site.get('url', ''),
                    confidence=60  # Medium confidence - needs verification
                )
            _update_osint_job(job_id, status='completed', result_count=len(found_sites))

        return {
            'status': 'success',
            'username': username,
            'found_count': len(found_sites),
            'results': found_sites
        }

    except subprocess.TimeoutExpired:
        if job_id:
            _update_osint_job(job_id, status='failed', error='Timeout')
        return {'status': 'error', 'message': f'Timeout after {timeout}s'}

    except Exception as e:
        if job_id:
            _update_osint_job(job_id, status='failed', error=str(e))
        return {'status': 'error', 'message': str(e)}


def run_sherlock_async(username: str, friend_id: int) -> int:
    """Run Sherlock in background thread.

    Args:
        username: Username to search
        friend_id: Friend ID to associate results

    Returns:
        Job ID for tracking
    """
    job_id = _create_osint_job(friend_id, 'sherlock')

    def _run():
        run_sherlock(username, friend_id)

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()

    return job_id


# === Google Dork Generator ===

def generate_birthday_dorks(name: str, extra_terms: List[str] = None) -> List[dict]:
    """Generate Google dork queries to find birthday information.

    Args:
        name: Person's name
        extra_terms: Additional search terms (location, school, etc.)

    Returns:
        List of dork queries with descriptions
    """
    dorks = []
    name_quoted = f'"{name}"'
    extras = ' '.join(f'"{t}"' for t in (extra_terms or []))

    # Birthday announcement patterns
    dorks.append({
        'query': f'{name_quoted} "happy birthday" {extras}',
        'description': 'Find birthday wishes posted publicly',
        'platforms': ['facebook', 'twitter', 'instagram']
    })

    dorks.append({
        'query': f'{name_quoted} "birthday" ("january" OR "february" OR "march" OR "april" OR "may" OR "june" OR "july" OR "august" OR "september" OR "october" OR "november" OR "december")',
        'description': 'Find mentions with month names',
        'platforms': ['any']
    })

    # Site-specific searches
    dorks.append({
        'query': f'site:twitter.com {name_quoted} birthday',
        'description': 'Twitter birthday mentions',
        'platforms': ['twitter']
    })

    dorks.append({
        'query': f'site:instagram.com {name_quoted} birthday',
        'description': 'Instagram birthday tags',
        'platforms': ['instagram']
    })

    dorks.append({
        'query': f'site:linkedin.com {name_quoted}',
        'description': 'LinkedIn profile (may show birth date in About)',
        'platforms': ['linkedin']
    })

    # "Born on" patterns
    dorks.append({
        'query': f'{name_quoted} ("born on" OR "born in" OR "birthday is")',
        'description': 'Direct birthday statements',
        'platforms': ['any']
    })

    # Zodiac clues
    zodiac_signs = [
        'aries', 'taurus', 'gemini', 'cancer', 'leo', 'virgo',
        'libra', 'scorpio', 'sagittarius', 'capricorn', 'aquarius', 'pisces'
    ]
    zodiac_query = ' OR '.join(f'"{sign}"' for sign in zodiac_signs)
    dorks.append({
        'query': f'{name_quoted} ({zodiac_query})',
        'description': 'Zodiac sign mentions (narrow down month)',
        'platforms': ['any']
    })

    # Age-based searches (requires current year guess)
    dorks.append({
        'query': f'{name_quoted} "turned" ("18" OR "21" OR "25" OR "30" OR "40" OR "50")',
        'description': 'Milestone birthday celebrations',
        'platforms': ['any']
    })

    return dorks


def generate_social_dorks(name: str, platforms: List[str] = None) -> List[dict]:
    """Generate dorks to find social media profiles.

    Args:
        name: Person's name
        platforms: Specific platforms to search (default: all major)

    Returns:
        List of dork queries
    """
    if platforms is None:
        platforms = ['instagram', 'twitter', 'facebook', 'linkedin', 'tiktok', 'youtube']

    dorks = []
    name_quoted = f'"{name}"'

    platform_sites = {
        'instagram': 'instagram.com',
        'twitter': 'twitter.com',
        'facebook': 'facebook.com',
        'linkedin': 'linkedin.com',
        'tiktok': 'tiktok.com',
        'youtube': 'youtube.com',
        'pinterest': 'pinterest.com',
        'snapchat': 'snapchat.com',
        'reddit': 'reddit.com'
    }

    for platform in platforms:
        site = platform_sites.get(platform)
        if site:
            dorks.append({
                'query': f'site:{site} {name_quoted}',
                'description': f'{platform.title()} profile search',
                'platform': platform
            })

    return dorks


# === OSINT Results Storage ===

def log_osint_result(
    friend_id: int,
    source: str,
    result_type: str,
    data: str,
    source_url: str = None,
    confidence: int = 50
) -> int:
    """Log an OSINT research result.

    Args:
        friend_id: Associated friend ID
        source: Source of result (sherlock, google_dork, manual, etc.)
        result_type: Type (username_found, birthday_hint, profile_link, etc.)
        data: Result data (JSON or text)
        source_url: URL where result was found
        confidence: Confidence score 0-100

    Returns:
        Result ID
    """
    from app import get_db

    conn = get_db()
    try:
        cursor = conn.execute(
            """INSERT INTO osint_results
               (friend_id, source, result_type, data, source_url, confidence)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (friend_id, source, result_type, data, source_url, confidence)
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_osint_results(friend_id: int, reviewed: bool = None) -> List[dict]:
    """Get OSINT results for a friend."""
    from app import get_db

    conn = get_db()
    try:
        query = "SELECT * FROM osint_results WHERE friend_id = ?"
        params = [friend_id]

        if reviewed is not None:
            query += " AND reviewed = ?"
            params.append(1 if reviewed else 0)

        query += " ORDER BY created_at DESC"
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def mark_result_reviewed(result_id: int, useful: bool = None) -> bool:
    """Mark an OSINT result as reviewed."""
    from app import get_db

    conn = get_db()
    try:
        useful_val = None
        if useful is True:
            useful_val = 1
        elif useful is False:
            useful_val = -1

        affected = conn.execute(
            "UPDATE osint_results SET reviewed = 1, useful = COALESCE(?, useful) WHERE id = ?",
            (useful_val, result_id)
        ).rowcount
        conn.commit()
        return affected > 0
    finally:
        conn.close()


def delete_osint_result(result_id: int) -> bool:
    """Delete an OSINT result."""
    from app import get_db

    conn = get_db()
    try:
        affected = conn.execute(
            "DELETE FROM osint_results WHERE id = ?", (result_id,)
        ).rowcount
        conn.commit()
        return affected > 0
    finally:
        conn.close()


# === Job Tracking ===

def _create_osint_job(friend_id: int, job_type: str) -> int:
    """Create a new OSINT job record."""
    from app import get_db

    conn = get_db()
    try:
        cursor = conn.execute(
            "INSERT INTO osint_jobs (friend_id, job_type, status) VALUES (?, ?, 'pending')",
            (friend_id, job_type)
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def _update_osint_job(
    job_id: int,
    status: str = None,
    result_count: int = None,
    error: str = None
) -> bool:
    """Update an OSINT job status."""
    from app import get_db

    updates = []
    params = []

    if status:
        updates.append("status = ?")
        params.append(status)
        if status == 'running':
            updates.append("started_at = ?")
            params.append(datetime.now().isoformat())
        elif status in ('completed', 'failed'):
            updates.append("completed_at = ?")
            params.append(datetime.now().isoformat())

    if result_count is not None:
        updates.append("result_count = ?")
        params.append(result_count)

    if error:
        updates.append("error_message = ?")
        params.append(error)

    if not updates:
        return False

    params.append(job_id)
    conn = get_db()
    try:
        affected = conn.execute(
            f"UPDATE osint_jobs SET {', '.join(updates)} WHERE id = ?",
            params
        ).rowcount
        conn.commit()
        return affected > 0
    finally:
        conn.close()


def get_osint_jobs(friend_id: int = None, status: str = None) -> List[dict]:
    """Get OSINT jobs with optional filters."""
    from app import get_db

    conn = get_db()
    try:
        query = "SELECT * FROM osint_jobs WHERE 1=1"
        params = []

        if friend_id:
            query += " AND friend_id = ?"
            params.append(friend_id)

        if status:
            query += " AND status = ?"
            params.append(status)

        query += " ORDER BY created_at DESC"
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


# === Research Suggestions ===

def get_research_suggestions(friend_id: int) -> dict:
    """Generate research suggestions for a friend.

    Args:
        friend_id: Friend ID

    Returns:
        dict with suggestions, dorks, and tips
    """
    from app.services import friends_service

    friend = friends_service.get_friend(friend_id)
    if not friend:
        return {'error': 'Friend not found'}

    suggestions = {
        'friend': {
            'id': friend['id'],
            'name': friend['name'],
            'nickname': friend.get('nickname'),
            'confidence': friend.get('confidence', 'unknown')
        },
        'birthday_dorks': [],
        'social_dorks': [],
        'tips': [],
        'sherlock_available': Config.SHERLOCK_ENABLED
    }

    # Generate dorks
    extra_terms = []
    if friend.get('nickname'):
        extra_terms.append(friend['nickname'])

    suggestions['birthday_dorks'] = generate_birthday_dorks(friend['name'], extra_terms)
    suggestions['social_dorks'] = generate_social_dorks(friend['name'])

    # Generate tips based on what we know
    existing_social = [s['platform'] for s in friend.get('social_links', [])]

    if not existing_social:
        suggestions['tips'].append({
            'priority': 'high',
            'tip': 'No social media links found. Try running Sherlock with likely usernames.'
        })
    else:
        suggestions['tips'].append({
            'priority': 'medium',
            'tip': f'Found profiles on: {", ".join(existing_social)}. Check these for birthday clues.'
        })

    if friend.get('confidence') == 'unknown':
        suggestions['tips'].append({
            'priority': 'high',
            'tip': 'Birthday completely unknown. Start with Google dork searches for "happy birthday" posts.'
        })
    elif friend.get('confidence') == 'uncertain':
        suggestions['tips'].append({
            'priority': 'medium',
            'tip': 'Birthday uncertain. Look for additional confirmation sources.'
        })

    # Check existing OSINT results
    results = get_osint_results(friend_id, reviewed=False)
    if results:
        suggestions['tips'].append({
            'priority': 'low',
            'tip': f'{len(results)} unreviewed OSINT results. Review these before running new searches.'
        })

    return suggestions
