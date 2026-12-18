"""Registration service: creation, updates, queries and validations."""

from ..config import Config
from ..db import get_db
from ..security import validate_email, validate_mobile, validate_register_number, validate_required
from ..utils import now_str, parse_dt
from datetime import datetime, timedelta, timezone


class ValidationError(Exception):
    """Raised when a registration fails validation."""


def get_event(event_id):
    db = get_db()
    return db.execute('SELECT * FROM events WHERE id = ?', (event_id,)).fetchone()


def event_open_for_registration(event):
    """Check event status and registration deadline. Returns error or None."""
    if event is None:
        return 'Event not found.'
    if event['status'] != 'published':
        return 'This event is not open for registration.'
    if event['registration_open'] and parse_dt(event['registration_open']) > parse_dt(_now()):
        return 'Registration has not opened yet.'
    if event['registration_close'] and parse_dt(event['registration_close']) < parse_dt(_now()):
        return 'Registration deadline has passed.'
    return None


def _now():
    from ..utils import now_str
    return now_str()


def count_verified_for_event(event_id):
    db = get_db()
    row = db.execute(
        "SELECT COUNT(*) AS c FROM registrations WHERE event_id = ? AND status = 'verified'",
        (event_id,),
    ).fetchone()
    return row['c']


def create_registration(event_id, fields):
    """Create a pending registration after validating all rules.

    fields: dict with student_name, register_number, department,
    academic_year, college_email, mobile.
    """
    event = get_event(event_id)
    err = event_open_for_registration(event)
    if err:
        raise ValidationError(err)

    err = validate_required(fields, ['student_name', 'register_number', 'department',
                                     'academic_year', 'college_email', 'mobile'])
    if err:
        raise ValidationError(err)
    if validate_register_number(fields['register_number']):
        raise ValidationError('Invalid register number.')
    if validate_email(fields['college_email']):
        raise ValidationError('Invalid email.')
    if validate_mobile(fields['mobile']):
        raise ValidationError('Invalid mobile number.')

    db = get_db()
    started_here = False

    # Entry precondition: never take over a transaction owned by another function.
    if db.in_transaction:
        raise RuntimeError(
            "create_registration() must be called with no active database transaction"
        )

    # Acquire BEGIN IMMEDIATE before the capacity check and cleanup.
    db.execute("BEGIN IMMEDIATE")
    started_here = True

    try:
        # Release capacity from stale pending registrations before checking limits.
        expire_stale_pending_registrations(event_id)

        dup = db.execute(
            'SELECT id FROM registrations WHERE event_id = ? AND status != \'cancelled\' '
            'AND (register_number = ? OR college_email = ?)',
            (event_id, fields['register_number'], fields['college_email']),
        ).fetchone()
        if dup is not None:
            raise ValidationError('Duplicate registration for this event.')

        count = count_non_cancelled_for_event(event_id)
        if count >= event['max_participants']:
            raise ValidationError('Event is full.')

        cur = db.execute(
            'INSERT INTO registrations (event_id, student_name, register_number, department, '
            'academic_year, college_email, mobile, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (event_id, fields['student_name'], fields['register_number'], fields['department'],
             fields['academic_year'], fields['college_email'], fields['mobile'], 'pending'),
        )

        # Commit conditional on started_here.
        if started_here:
            db.commit()
    except ValidationError:
        # Roll back only the transaction we started; never mask the ValidationError.
        if started_here:
            try:
                db.rollback()
            except Exception:
                pass
        raise
    except Exception:
        # Roll back only the transaction we started; never mask the original exception.
        if started_here:
            try:
                db.rollback()
            except Exception:
                pass
        raise

    row = db.execute('SELECT * FROM registrations WHERE id = ?', (cur.lastrowid,)).fetchone()
    return row


def count_non_cancelled_for_event(event_id):
    """Count registrations that still consume capacity (pending + verified)."""
    db = get_db()
    row = db.execute(
        "SELECT COUNT(*) AS c FROM registrations WHERE event_id = ? AND status != 'cancelled'",
        (event_id,),
    ).fetchone()
    return row['c']


def expire_stale_pending_registrations(event_id):
    """Soft-cancel stale pending registrations and invalidate their OTPs.

    Only pending registrations older than the configured expiry window are
    affected. Verified registrations are never touched.
    """
    db = get_db()
    expiry_minutes = Config.PENDING_REGISTRATION_EXPIRY_MINUTES
    # Use UTC for consistency with created_at (stored via SQLite datetime('now')).
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=expiry_minutes)).strftime(
        '%Y-%m-%d %H:%M:%S'
    )
    stale = db.execute(
        'SELECT id FROM registrations WHERE event_id = ? AND status = ? AND created_at < ?',
        (event_id, 'pending', cutoff),
    ).fetchall()
    if not stale:
        return 0
    stale_ids = [r['id'] for r in stale]
    placeholders = ','.join('?' for _ in stale_ids)
    db.execute(
        f"UPDATE registrations SET status = 'cancelled' WHERE id IN ({placeholders}) AND status = 'pending'",
        stale_ids,
    )
    db.execute(
        f"UPDATE email_otps SET consumed = 1 WHERE registration_id IN ({placeholders}) AND consumed = 0",
        stale_ids,
    )
    return len(stale_ids)


def get_registration(registration_id):
    db = get_db()
    return db.execute('SELECT * FROM registrations WHERE id = ?', (registration_id,)).fetchone()


def update_registration(registration_id, fields):
    """Update editable registration details (admin edit)."""
    reg = get_registration(registration_id)
    if reg is None:
        raise ValidationError('Registration not found.')

    err = validate_required(fields, ['student_name', 'register_number', 'department',
                                     'academic_year', 'college_email', 'mobile'])
    if err:
        raise ValidationError(err)
    if validate_register_number(fields['register_number']):
        raise ValidationError('Invalid register number.')
    if validate_email(fields['college_email']):
        raise ValidationError('Invalid email.')
    if validate_mobile(fields['mobile']):
        raise ValidationError('Invalid mobile number.')

    db = get_db()
    dup = db.execute(
        'SELECT id FROM registrations WHERE event_id = ? AND (register_number = ? OR college_email = ?) '
        'AND id != ?',
        (reg['event_id'], fields['register_number'], fields['college_email'], registration_id),
    ).fetchone()
    if dup is not None:
        raise ValidationError('Duplicate registration for this event.')

    db.execute(
        'UPDATE registrations SET student_name = ?, register_number = ?, department = ?, '
        'academic_year = ?, college_email = ?, mobile = ? WHERE id = ?',
        (fields['student_name'], fields['register_number'], fields['department'],
         fields['academic_year'], fields['college_email'], fields['mobile'], registration_id),
    )
    db.commit()
    return get_registration(registration_id)


def list_registrations(event_id=None, status=None, search=None, department=None):
    db = get_db()
    sql = 'SELECT r.*, e.title AS event_title FROM registrations r JOIN events e ON e.id = r.event_id'
    clauses = []
    params = []
    if event_id is not None:
        clauses.append('r.event_id = ?')
        params.append(event_id)
    if status is not None:
        clauses.append('r.status = ?')
        params.append(status)
    if department is not None:
        clauses.append('r.department = ?')
        params.append(department)
    if search:
        clauses.append('(r.student_name LIKE ? OR r.register_number LIKE ? OR r.college_email LIKE ?)')
        like = f'%{search}%'
        params.extend([like, like, like])
    if clauses:
        sql += ' WHERE ' + ' AND '.join(clauses)
    sql += ' ORDER BY r.created_at DESC'
    return db.execute(sql, params).fetchall()


def get_registrations_for_event(event_id):
    return list_registrations(event_id=event_id)


def get_registration_by_email(email):
    """Return the most recent registration for the given email."""
    db = get_db()
    return db.execute(
        'SELECT * FROM registrations WHERE college_email = ? ORDER BY id DESC LIMIT 1',
        (email,),
    ).fetchone()
