"""Event service: creation, updates, status transitions and queries."""

from ..db import get_db
from ..utils import parse_dt
from ..security import audit


def validate_event_fields(fields):
    """Validate event form fields. Returns error message or None."""
    if not fields.get('title', '').strip():
        return 'Event title is required.'
    try:
        max_participants = int(fields.get('max_participants', 0))
    except (TypeError, ValueError):
        return 'Maximum participants must be a number.'
    if max_participants <= 0:
        return 'Maximum participants must be positive.'
    for key in ('event_date', 'registration_open', 'registration_close'):
        v = fields.get(key, '').strip() if isinstance(fields.get(key, ''), str) else ''
        if v:
            try:
                parse_dt(v)
            except ValueError:
                return f'Invalid date format for {key}.'
    if fields.get('registration_open') and fields.get('registration_close'):
        if parse_dt(fields['registration_open']) > parse_dt(fields['registration_close']):
            return 'Registration opening date must be before the closing date.'
    return None


def _normalize_date(value, end_of_day=False):
    """Normalize a date/datetime string for storage.

    Full datetimes keep their time. Date-only values get 00:00:00, or
    23:59:59 when `end_of_day` is set (registration_close).
    Returns None for empty values.
    """
    v = value.strip() if isinstance(value, str) else ''
    if not v:
        return None
    dt = parse_dt(v)
    if ' ' in v:
        return dt.strftime('%Y-%m-%d %H:%M:%S')
    suffix = '23:59:59' if end_of_day else '00:00:00'
    return dt.strftime('%Y-%m-%d') + ' ' + suffix


def create_event(fields, user_id):
    err = validate_event_fields(fields)
    if err:
        raise ValueError(err)
    db = get_db()
    cur = db.execute(
        'INSERT INTO events (title, description, venue, event_date, registration_open, '
        'registration_close, max_participants, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
        (fields['title'].strip(), fields.get('description', '').strip(),
         fields.get('venue', '').strip() or None,
         _normalize_date(fields.get('event_date')),
         _normalize_date(fields.get('registration_open')),
         _normalize_date(fields.get('registration_close'), end_of_day=True),
         int(fields['max_participants']), 'draft'),
    )
    db.commit()
    row = db.execute('SELECT * FROM events WHERE id = ?', (cur.lastrowid,)).fetchone()
    audit('event.create', 'event', row['id'], {'title': row['title']})
    return row


def get_event(event_id):
    db = get_db()
    return db.execute('SELECT * FROM events WHERE id = ?', (event_id,)).fetchone()


def update_event(event_id, fields):
    err = validate_event_fields(fields)
    if err:
        raise ValueError(err)
    event = get_event(event_id)
    if event is None:
        raise ValueError('Event not found.')
    db = get_db()
    db.execute(
        'UPDATE events SET title = ?, description = ?, venue = ?, event_date = ?, '
        'registration_open = ?, registration_close = ?, max_participants = ? WHERE id = ?',
        (fields['title'].strip(), fields.get('description', '').strip(),
         fields.get('venue', '').strip() or None,
         _normalize_date(fields.get('event_date')),
         _normalize_date(fields.get('registration_open')),
         _normalize_date(fields.get('registration_close'), end_of_day=True),
         int(fields['max_participants']), event_id),
    )
    db.commit()
    audit('event.update', 'event', event_id, {'title': fields['title'].strip()})
    return get_event(event_id)


def set_event_status(event_id, status):
    event = get_event(event_id)
    if event is None:
        raise ValueError('Event not found.')
    db = get_db()
    db.execute('UPDATE events SET status = ?, updated_at = ? WHERE id = ?',
                (status, db.execute("SELECT datetime('now')").fetchone()[0], event_id))
    db.commit()
    audit('event.status', 'event', event_id, {'status': status})
    return get_event(event_id)


def delete_event(event_id):
    db = get_db()
    db.execute('DELETE FROM events WHERE id = ?', (event_id,))
    db.commit()
    audit('event.delete', 'event', event_id)


def list_events(status=None, search=None, sort='created'):
    db = get_db()
    sql = 'SELECT * FROM events'
    clauses = []
    params = []
    if status is not None:
        clauses.append('status = ?')
        params.append(status)
    if search:
        clauses.append('(title LIKE ? OR venue LIKE ?)')
        like = f'%{search}%'
        params.extend([like, like])
    if clauses:
        sql += ' WHERE ' + ' AND '.join(clauses)
    order = {
        'created': 'created_at DESC',
        'title': 'title ASC',
        'date': 'event_date ASC',
    }.get(sort, 'created_at DESC')
    sql += f' ORDER BY {order}'
    return db.execute(sql, params).fetchall()
