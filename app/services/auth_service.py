"""Authentication service: user management, login, organizer assignment."""

from ..db import get_db
from ..security import check_password, hash_password, audit


def create_user(username, password, role, email=None):
    """Create a user with a hashed password. Returns the user row."""
    db = get_db()
    cur = db.execute(
        'INSERT INTO users (username, password_hash, role, email) VALUES (?, ?, ?, ?)',
        (username, hash_password(password), role, email),
    )
    db.commit()
    row = db.execute('SELECT * FROM users WHERE id = ?', (cur.lastrowid,)).fetchone()
    audit('user.create', 'user', row['id'], {'username': username, 'role': role})
    return row


def authenticate(username, password):
    """Return the user row if credentials match, else None."""
    db = get_db()
    row = db.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    if row is None or not check_password(password, row['password_hash']):
        return None
    return row


def get_user_by_id(user_id):
    db = get_db()
    return db.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()


def get_user_by_username(username):
    db = get_db()
    return db.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()


def get_users(role=None):
    db = get_db()
    if role:
        return db.execute('SELECT * FROM users WHERE role = ?', (role,)).fetchall()
    return db.execute('SELECT * FROM users ORDER BY id').fetchall()


def get_organizer_events(organizer_id):
    """Return the event ids assigned to an organizer."""
    db = get_db()
    rows = db.execute(
        'SELECT event_id FROM organizer_events WHERE organizer_id = ? ORDER BY event_id',
        (organizer_id,),
    ).fetchall()
    return [r['event_id'] for r in rows]


def is_organizer_for_event(organizer_id, event_id):
    db = get_db()
    row = db.execute(
        'SELECT 1 FROM organizer_events WHERE organizer_id = ? AND event_id = ?',
        (organizer_id, event_id),
    ).fetchone()
    return row is not None


def assign_organizer_to_event(organizer_id, event_id, admin_id):
    """Assign an organizer to an event (idempotent)."""
    db = get_db()
    db.execute(
        'INSERT OR IGNORE INTO organizer_events (organizer_id, event_id, assigned_by) VALUES (?, ?, ?)',
        (organizer_id, event_id, admin_id),
    )
    db.commit()
    audit('organizer.assign', 'organizer_event', event_id,
          {'organizer_id': organizer_id, 'event_id': event_id})


def remove_organizer_from_event(organizer_id, event_id):
    db = get_db()
    db.execute(
        'DELETE FROM organizer_events WHERE organizer_id = ? AND event_id = ?',
        (organizer_id, event_id),
    )
    db.commit()
    audit('organizer.unassign', 'organizer_event', event_id,
          {'organizer_id': organizer_id, 'event_id': event_id})
