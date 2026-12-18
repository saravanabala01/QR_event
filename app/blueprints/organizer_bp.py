"""Organizer blueprint: assigned events, event details, attendance history
and the QR scanner page."""

from flask import Blueprint, abort, render_template, request

from ..security import role_required, organizer_event_required
from ..services import event_service, registration_service, auth_service

bp = Blueprint('organizer', __name__, url_prefix='/organizer')


def attendance_for_event(event_id):
    from ..db import get_db
    db = get_db()
    rows = db.execute(
        'SELECT a.*, r.student_name FROM attendance a JOIN registrations r ON r.id = a.registration_id '
        'WHERE a.event_id = ? ORDER BY a.checked_in_at', (event_id,),
    ).fetchall()
    return [dict(r) for r in rows]


@bp.route('/dashboard')
@role_required('organizer')
def dashboard():
    from flask_login import current_user
    ids = auth_service.get_organizer_events(current_user.id)
    events = event_service.list_events()
    assigned = [e for e in events if e['id'] in ids]
    stats = []
    for e in assigned:
        regs = registration_service.get_registrations_for_event(e['id'])
        att = attendance_for_event(e['id'])
        stats.append({'event': e, 'registrations': len(regs),
                      'attendance': len(att)})
    return render_template('organizer/dashboard.html', stats=stats)


@bp.route('/events')
@role_required('organizer')
def organizer_events():
    from flask_login import current_user
    ids = auth_service.get_organizer_events(current_user.id)
    events = event_service.list_events()
    assigned = [e for e in events if e['id'] in ids]
    return render_template('organizer/events.html', events=assigned)


@bp.route('/events/<int:event_id>')
@role_required('organizer')
@organizer_event_required
def organizer_event_detail(event_id):
    event = event_service.get_event(event_id)
    if event is None:
        abort(404)
    search = request.args.get('search', '').strip()
    regs = registration_service.list_registrations(event_id=event_id, search=search or None)
    return render_template('organizer/event_detail.html', event=event, regs=regs)


@bp.route('/events/<int:event_id>/attendance')
@role_required('organizer')
@organizer_event_required
def organizer_event_attendance(event_id):
    att = attendance_for_event(event_id)
    return render_template('organizer/attendance.html', event_id=event_id, attendance=att)


@bp.route('/scan')
@role_required('organizer')
def scan():
    from flask_login import current_user
    ids = auth_service.get_organizer_events(current_user.id)
    events = event_service.list_events()
    assigned = [e for e in events if e['id'] in ids]
    return render_template('organizer/scan.html', events=assigned)
