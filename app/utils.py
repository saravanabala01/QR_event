"""Small time helpers."""

from datetime import datetime


def now_str():
    """Current local time as 'YYYY-MM-DD HH:MM:SS' (matches SQLite default)."""
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def parse_dt(s):
    """Parse a 'YYYY-MM-DD HH:MM:SS' or 'YYYY-MM-DD' string into a datetime.

    Date-only values are interpreted as midnight at the start of the day.
    """
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d'):
        try:
            return datetime.strptime(s, fmt)
        except (ValueError, TypeError):
            continue
    raise ValueError(f'Invalid datetime: {s!r}')


def is_expired(s, now=None):
    """Check whether a stored datetime string is in the past."""
    if now is None:
        now = datetime.now()
    return parse_dt(s) <= now
