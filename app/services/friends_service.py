"""Friends service for CRUD operations on friend profiles."""

from __future__ import annotations

from datetime import datetime
from typing import Optional, List


def create_friend(
    name: str,
    nickname: str = None,
    photo_url: str = None,
    birthday: str = None,
    birth_year: int = None,
    confidence: str = 'unknown',
    notes: str = None,
    research_priority: int = 0
) -> int:
    """Create a new friend profile.

    Args:
        name: Friend's full name
        nickname: Optional nickname
        photo_url: URL to profile photo
        birthday: Birthday in YYYY-MM-DD or MM-DD format
        birth_year: Birth year if known separately
        confidence: Birthday confidence level (confirmed, likely, uncertain, unknown)
        notes: Additional notes
        research_priority: Research priority (0=none, 1=low, 2=medium, 3=high)

    Returns:
        The new friend ID
    """
    from app import get_db

    conn = get_db()
    try:
        cursor = conn.execute(
            """INSERT INTO friends
               (name, nickname, photo_url, birthday, birth_year, confidence, notes, research_priority, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (name, nickname, photo_url, birthday, birth_year, confidence, notes,
             research_priority, datetime.now().isoformat(), datetime.now().isoformat())
        )
        conn.commit()
        friend_id = cursor.lastrowid

        # Create default reminder for this friend
        conn.execute(
            "INSERT INTO reminders (friend_id, days_before, enabled) VALUES (?, 7, 1)",
            (friend_id,)
        )
        conn.commit()

        return friend_id
    finally:
        conn.close()


def get_friend(friend_id: int) -> Optional[dict]:
    """Get a friend by ID with contacts and social links."""
    from app import get_db

    conn = get_db()
    try:
        row = conn.execute(
            "SELECT * FROM friends WHERE id = ?", (friend_id,)
        ).fetchone()

        if not row:
            return None

        friend = dict(row)

        # Get contacts
        contacts = conn.execute(
            "SELECT * FROM contacts WHERE friend_id = ? ORDER BY created_at",
            (friend_id,)
        ).fetchall()
        friend['contacts'] = [dict(c) for c in contacts]

        # Get social links
        social = conn.execute(
            "SELECT * FROM social_links WHERE friend_id = ? ORDER BY platform",
            (friend_id,)
        ).fetchall()
        friend['social_links'] = [dict(s) for s in social]

        # Get reminder settings
        reminder = conn.execute(
            "SELECT * FROM reminders WHERE friend_id = ?",
            (friend_id,)
        ).fetchone()
        friend['reminder'] = dict(reminder) if reminder else None

        return friend
    finally:
        conn.close()


def list_friends(
    search: str = None,
    research_priority: int = None,
    confidence: str = None,
    limit: int = 100
) -> List[dict]:
    """List friends with optional filters."""
    from app import get_db

    conn = get_db()
    try:
        query = "SELECT * FROM friends WHERE 1=1"
        params = []

        if search:
            query += " AND (name LIKE ? OR nickname LIKE ?)"
            params.extend([f'%{search}%', f'%{search}%'])

        if research_priority is not None:
            query += " AND research_priority = ?"
            params.append(research_priority)

        if confidence:
            query += " AND confidence = ?"
            params.append(confidence)

        query += " ORDER BY name ASC LIMIT ?"
        params.append(limit)

        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def update_friend(friend_id: int, **kwargs) -> bool:
    """Update a friend profile.

    Args:
        friend_id: Friend ID to update
        **kwargs: Fields to update

    Returns:
        True if friend was updated
    """
    from app import get_db

    allowed_fields = {'name', 'nickname', 'photo_url', 'birthday', 'birth_year',
                      'confidence', 'notes', 'research_priority'}
    updates = {k: v for k, v in kwargs.items() if k in allowed_fields and v is not None}

    if not updates:
        return False

    updates['updated_at'] = datetime.now().isoformat()
    set_clause = ', '.join(f'{k} = ?' for k in updates.keys())
    values = list(updates.values()) + [friend_id]

    conn = get_db()
    try:
        affected = conn.execute(
            f"UPDATE friends SET {set_clause} WHERE id = ?",
            values
        ).rowcount
        conn.commit()
        return affected > 0
    finally:
        conn.close()


def delete_friend(friend_id: int) -> bool:
    """Delete a friend and all associated data."""
    from app import get_db

    conn = get_db()
    try:
        affected = conn.execute(
            "DELETE FROM friends WHERE id = ?", (friend_id,)
        ).rowcount
        conn.commit()
        return affected > 0
    finally:
        conn.close()


# === Contacts ===

def add_contact(friend_id: int, contact_type: str, value: str, label: str = None) -> int:
    """Add a contact (phone/email) to a friend."""
    from app import get_db

    conn = get_db()
    try:
        cursor = conn.execute(
            "INSERT INTO contacts (friend_id, contact_type, value, label) VALUES (?, ?, ?, ?)",
            (friend_id, contact_type, value, label)
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def delete_contact(contact_id: int) -> bool:
    """Delete a contact."""
    from app import get_db

    conn = get_db()
    try:
        affected = conn.execute(
            "DELETE FROM contacts WHERE id = ?", (contact_id,)
        ).rowcount
        conn.commit()
        return affected > 0
    finally:
        conn.close()


# === Social Links ===

def add_social_link(
    friend_id: int,
    platform: str,
    username: str = None,
    profile_url: str = None,
    verified: bool = False
) -> int:
    """Add a social media link to a friend."""
    from app import get_db

    conn = get_db()
    try:
        cursor = conn.execute(
            """INSERT INTO social_links (friend_id, platform, username, profile_url, verified)
               VALUES (?, ?, ?, ?, ?)""",
            (friend_id, platform, username, profile_url, 1 if verified else 0)
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def update_social_link(link_id: int, **kwargs) -> bool:
    """Update a social link."""
    from app import get_db

    allowed_fields = {'platform', 'username', 'profile_url', 'verified'}
    updates = {k: v for k, v in kwargs.items() if k in allowed_fields and v is not None}

    if not updates:
        return False

    if 'verified' in updates:
        updates['verified'] = 1 if updates['verified'] else 0

    set_clause = ', '.join(f'{k} = ?' for k in updates.keys())
    values = list(updates.values()) + [link_id]

    conn = get_db()
    try:
        affected = conn.execute(
            f"UPDATE social_links SET {set_clause} WHERE id = ?",
            values
        ).rowcount
        conn.commit()
        return affected > 0
    finally:
        conn.close()


def delete_social_link(link_id: int) -> bool:
    """Delete a social link."""
    from app import get_db

    conn = get_db()
    try:
        affected = conn.execute(
            "DELETE FROM social_links WHERE id = ?", (link_id,)
        ).rowcount
        conn.commit()
        return affected > 0
    finally:
        conn.close()


def replace_social_links(friend_id: int, social_links: List[dict]) -> None:
    """Replace all social links for a friend.

    Deletes existing links and creates new ones from the provided list.

    Args:
        friend_id: The friend ID
        social_links: List of dicts with platform, username, profile_url
    """
    from app import get_db

    conn = get_db()
    try:
        # Delete existing social links
        conn.execute("DELETE FROM social_links WHERE friend_id = ?", (friend_id,))

        # Insert new links
        for link in social_links:
            if link.get('platform'):
                conn.execute(
                    """INSERT INTO social_links (friend_id, platform, username, profile_url, verified)
                       VALUES (?, ?, ?, ?, ?)""",
                    (friend_id, link['platform'].lower(), link.get('username'),
                     link.get('profile_url'), 0)
                )

        conn.commit()
    finally:
        conn.close()


# === Research Queue ===

def get_research_queue(limit: int = 20) -> List[dict]:
    """Get friends needing OSINT research, ordered by priority."""
    from app import get_db

    conn = get_db()
    try:
        rows = conn.execute(
            """SELECT f.*,
                      (SELECT COUNT(*) FROM osint_results WHERE friend_id = f.id) as result_count,
                      (SELECT COUNT(*) FROM social_links WHERE friend_id = f.id) as social_count
               FROM friends f
               WHERE f.confidence IN ('unknown', 'uncertain') OR f.research_priority > 0
               ORDER BY f.research_priority DESC, f.confidence ASC, f.name ASC
               LIMIT ?""",
            (limit,)
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()
