"""Birthday service for date calculations and queries."""

from __future__ import annotations

from datetime import datetime, date, timedelta
from typing import Optional, List, Tuple
import re


def parse_birthday(birthday_str: str) -> Tuple[Optional[int], Optional[int], Optional[int]]:
    """Parse a birthday string into (year, month, day).

    Supports formats:
    - YYYY-MM-DD (full date)
    - MM-DD (month-day only)
    - Month Day (e.g., "January 15")
    - Day Month (e.g., "15 January")

    Returns:
        tuple: (year or None, month, day)
    """
    if not birthday_str:
        return None, None, None

    birthday_str = birthday_str.strip()

    # Try YYYY-MM-DD
    match = re.match(r'^(\d{4})-(\d{1,2})-(\d{1,2})$', birthday_str)
    if match:
        return int(match.group(1)), int(match.group(2)), int(match.group(3))

    # Try MM-DD
    match = re.match(r'^(\d{1,2})-(\d{1,2})$', birthday_str)
    if match:
        return None, int(match.group(1)), int(match.group(2))

    # Try Month Day or Day Month
    months = {
        'january': 1, 'february': 2, 'march': 3, 'april': 4,
        'may': 5, 'june': 6, 'july': 7, 'august': 8,
        'september': 9, 'october': 10, 'november': 11, 'december': 12,
        'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'jun': 6, 'jul': 7,
        'aug': 8, 'sep': 9, 'sept': 9, 'oct': 10, 'nov': 11, 'dec': 12
    }

    # Month Day (January 15)
    match = re.match(r'^([a-zA-Z]+)\s+(\d{1,2})$', birthday_str)
    if match:
        month_name = match.group(1).lower()
        if month_name in months:
            return None, months[month_name], int(match.group(2))

    # Day Month (15 January)
    match = re.match(r'^(\d{1,2})\s+([a-zA-Z]+)$', birthday_str)
    if match:
        month_name = match.group(2).lower()
        if month_name in months:
            return None, months[month_name], int(match.group(1))

    return None, None, None


def get_birthday_month_day(birthday_str: str) -> Tuple[Optional[int], Optional[int]]:
    """Extract just month and day from a birthday string."""
    _, month, day = parse_birthday(birthday_str)
    return month, day


def days_until_birthday(birthday_str: str, from_date: date = None) -> Optional[int]:
    """Calculate days until the next birthday.

    Args:
        birthday_str: Birthday string in supported format
        from_date: Date to calculate from (defaults to today)

    Returns:
        Number of days until birthday, or None if can't parse
    """
    month, day = get_birthday_month_day(birthday_str)
    if not month or not day:
        return None

    if from_date is None:
        from_date = date.today()

    # Build this year's birthday
    try:
        this_year_bday = date(from_date.year, month, day)
    except ValueError:
        # Invalid date (e.g., Feb 29 on non-leap year)
        return None

    if this_year_bday >= from_date:
        return (this_year_bday - from_date).days

    # Birthday already passed this year
    try:
        next_year_bday = date(from_date.year + 1, month, day)
    except ValueError:
        return None

    return (next_year_bday - from_date).days


def calculate_age(birthday_str: str, birth_year: int = None, as_of: date = None) -> Optional[int]:
    """Calculate age from birthday.

    Args:
        birthday_str: Birthday string
        birth_year: Birth year if known
        as_of: Date to calculate age as of (defaults to today)

    Returns:
        Age in years, or None if year unknown
    """
    year, month, day = parse_birthday(birthday_str)
    if year is None:
        year = birth_year

    if not year or not month or not day:
        return None

    if as_of is None:
        as_of = date.today()

    try:
        birth_date = date(year, month, day)
    except ValueError:
        return None

    age = as_of.year - birth_date.year
    if (as_of.month, as_of.day) < (birth_date.month, birth_date.day):
        age -= 1

    return age


def get_todays_birthdays() -> List[dict]:
    """Get all friends whose birthday is today."""
    from app import get_db

    today = date.today()
    today_mmdd = f"{today.month:02d}-{today.day:02d}"

    conn = get_db()
    try:
        # Match both YYYY-MM-DD and MM-DD formats
        rows = conn.execute(
            """SELECT * FROM friends
               WHERE (birthday LIKE ? OR birthday LIKE ?)
               AND confidence != 'unknown'
               ORDER BY name""",
            (f'%-{today_mmdd}', today_mmdd)
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_upcoming_birthdays(days: int = 30, include_today: bool = True) -> List[dict]:
    """Get friends with upcoming birthdays.

    Args:
        days: Number of days to look ahead
        include_today: Include today's birthdays

    Returns:
        List of friends with days_until field added
    """
    from app import get_db

    conn = get_db()
    try:
        rows = conn.execute(
            """SELECT * FROM friends
               WHERE birthday IS NOT NULL AND birthday != ''
               AND confidence != 'unknown'
               ORDER BY name"""
        ).fetchall()

        upcoming = []
        for row in rows:
            friend = dict(row)
            days_left = days_until_birthday(friend['birthday'])

            if days_left is None:
                continue

            if days_left == 0 and not include_today:
                continue

            if days_left <= days:
                friend['days_until'] = days_left
                friend['age'] = calculate_age(friend['birthday'], friend.get('birth_year'))
                upcoming.append(friend)

        # Sort by days until birthday
        upcoming.sort(key=lambda x: x['days_until'])
        return upcoming
    finally:
        conn.close()


def get_birthday_calendar(year: int = None, month: int = None) -> List[dict]:
    """Get birthdays for calendar view.

    Args:
        year: Year to display (defaults to current)
        month: Month to display (defaults to current)

    Returns:
        List of birthdays with calendar positioning
    """
    from app import get_db
    import calendar

    if year is None:
        year = date.today().year
    if month is None:
        month = date.today().month

    conn = get_db()
    try:
        rows = conn.execute(
            """SELECT id, name, nickname, birthday, birth_year, confidence
               FROM friends
               WHERE birthday IS NOT NULL AND birthday != ''
               ORDER BY name"""
        ).fetchall()

        birthdays_by_day = {}
        for row in rows:
            friend = dict(row)
            bday_month, bday_day = get_birthday_month_day(friend['birthday'])

            if bday_month == month:
                if bday_day not in birthdays_by_day:
                    birthdays_by_day[bday_day] = []
                friend['age'] = calculate_age(friend['birthday'], friend.get('birth_year'),
                                              date(year, month, bday_day))
                birthdays_by_day[bday_day].append(friend)

        # Build calendar structure
        cal = calendar.Calendar(firstweekday=6)  # Sunday start
        weeks = []
        for week in cal.monthdayscalendar(year, month):
            week_data = []
            for day in week:
                if day == 0:
                    week_data.append({'day': 0, 'birthdays': []})
                else:
                    week_data.append({
                        'day': day,
                        'is_today': (year == date.today().year and
                                     month == date.today().month and
                                     day == date.today().day),
                        'birthdays': birthdays_by_day.get(day, [])
                    })
            weeks.append(week_data)

        return {
            'year': year,
            'month': month,
            'month_name': calendar.month_name[month],
            'weeks': weeks,
            'prev_month': month - 1 if month > 1 else 12,
            'prev_year': year if month > 1 else year - 1,
            'next_month': month + 1 if month < 12 else 1,
            'next_year': year if month < 12 else year + 1
        }
    finally:
        conn.close()


def get_birthday_stats() -> dict:
    """Get birthday statistics."""
    from app import get_db

    conn = get_db()
    try:
        total = conn.execute("SELECT COUNT(*) FROM friends").fetchone()[0]
        confirmed = conn.execute(
            "SELECT COUNT(*) FROM friends WHERE confidence = 'confirmed'"
        ).fetchone()[0]
        likely = conn.execute(
            "SELECT COUNT(*) FROM friends WHERE confidence = 'likely'"
        ).fetchone()[0]
        uncertain = conn.execute(
            "SELECT COUNT(*) FROM friends WHERE confidence = 'uncertain'"
        ).fetchone()[0]
        unknown = conn.execute(
            "SELECT COUNT(*) FROM friends WHERE confidence = 'unknown' OR birthday IS NULL"
        ).fetchone()[0]

        # Count by month
        monthly = {}
        rows = conn.execute(
            "SELECT birthday FROM friends WHERE birthday IS NOT NULL AND birthday != ''"
        ).fetchall()
        for row in rows:
            month, _ = get_birthday_month_day(row['birthday'])
            if month:
                monthly[month] = monthly.get(month, 0) + 1

        return {
            'total_friends': total,
            'by_confidence': {
                'confirmed': confirmed,
                'likely': likely,
                'uncertain': uncertain,
                'unknown': unknown
            },
            'by_month': monthly,
            'coverage_percent': round((total - unknown) / total * 100, 1) if total else 0
        }
    finally:
        conn.close()
