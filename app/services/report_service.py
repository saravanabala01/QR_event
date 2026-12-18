"""Report and dashboard statistics service."""

from ..db import get_db


def total_events():
    db = get_db()
    return db.execute('SELECT COUNT(*) AS c FROM events').fetchone()['c']


def total_registrations():
    db = get_db()
    return db.execute('SELECT COUNT(*) AS c FROM registrations').fetchone()['c']


def total_verified_registrations():
    db = get_db()
    return db.execute("SELECT COUNT(*) AS c FROM registrations WHERE status = 'verified'").fetchone()['c']


def total_attendance():
    db = get_db()
    return db.execute('SELECT COUNT(*) AS c FROM attendance').fetchone()['c']


def pending_checkins():
    db = get_db()
    row = db.execute(
        "SELECT COUNT(*) AS c FROM registrations r WHERE r.status = 'verified' "
        "AND NOT EXISTS (SELECT 1 FROM attendance a WHERE a.registration_id = r.id)"
    ).fetchone()
    return row['c']


def attendance_percentage():
    verified = total_verified_registrations()
    if verified == 0:
        return 0.0
    return round(total_attendance() * 100.0 / verified, 2)


def event_stats():
    db = get_db()
    rows = db.execute(
        'SELECT e.id, e.title, '
        ' (SELECT COUNT(*) FROM registrations r WHERE r.event_id = e.id) AS total_registrations, '
        ' (SELECT COUNT(*) FROM registrations r WHERE r.event_id = e.id AND r.status = \'verified\') AS verified_registrations, '
        ' (SELECT COUNT(*) FROM attendance a WHERE a.event_id = e.id) AS total_attendance '
        'FROM events e ORDER BY e.title'
    ).fetchall()
    return [dict(r) for r in rows]


def department_stats():
    db = get_db()
    rows = db.execute(
        'SELECT r.department, '
        ' COUNT(*) AS total_registrations, '
        ' SUM(CASE WHEN r.status = \'verified\' THEN 1 ELSE 0 END) AS verified_registrations, '
        ' (SELECT COUNT(*) FROM attendance a JOIN registrations r2 ON r2.id = a.registration_id '
        '  WHERE r2.department = r.department) AS total_attendance '
        'FROM registrations r GROUP BY r.department ORDER BY r.department'
    ).fetchall()
    return [dict(r) for r in rows]


def export_data(group='event'):
    """Return rows for CSV/Excel export.

    group: 'event' or 'department'.
    """
    db = get_db()
    rows = []
    if group == 'event':
        data = event_stats()
        for r in data:
            rows.append({
                'Event': r['title'],
                'Total Registrations': r['total_registrations'],
                'Verified Registrations': r['verified_registrations'],
                'Attendance': r['total_attendance'],
            })
    else:
        data = department_stats()
        for r in data:
            rows.append({
                'Department': r['department'],
                'Total Registrations': r['total_registrations'],
                'Verified Registrations': r['verified_registrations'],
                'Attendance': r['total_attendance'],
            })
    return rows
