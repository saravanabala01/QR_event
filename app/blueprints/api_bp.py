"""API blueprint: QR scan processing and report exports (JSON/CSV/Excel)."""

import csv
import io

from flask import Blueprint, abort, jsonify, request, send_file

from ..security import role_required, login_required
from ..services import qr_service, registration_service
from ..services.report_service import (total_events, total_registrations,
                                        total_verified_registrations,
                                        total_attendance, pending_checkins,
                                        attendance_percentage, event_stats,
                                        department_stats, export_data)

bp = Blueprint('api', __name__, url_prefix='/api')


@bp.route('/scan', methods=['POST'])
@login_required
def scan_ticket():
    """Process a scanned QR token. Expects JSON: {"token": "..."}."""
    if not request.is_json:
        return jsonify({'status': 'error', 'message': 'Invalid request.'}), 400
    data = request.get_json()
    token = data.get('token') if isinstance(data, dict) else None
    if not token or not isinstance(token, str):
        return jsonify({'status': 'invalid', 'message': 'No token provided.'}), 400

    row = qr_service.find_token_by_string(token)
    if row is None:
        return jsonify({'status': 'invalid', 'message': 'Invalid QR ticket.'})

    if row['status'] == 'revoked':
        return jsonify({'status': 'revoked', 'message': 'This ticket has been revoked.'})

    reg = registration_service.get_registration(row['registration_id'])
    if reg is None or reg['status'] != 'verified':
        return jsonify({'status': 'invalid', 'message': 'Invalid QR ticket.'})

    # Organizers may only check in tickets for events assigned to them.
    from flask_login import current_user
    from ..services.auth_service import is_organizer_for_event
    if current_user.role == 'organizer' and not is_organizer_for_event(current_user.id, reg['event_id']):
        return jsonify({'status': 'invalid', 'message': 'This event is not assigned to you.'})

    from ..db import get_db
    db = get_db()
    existing = db.execute(
        'SELECT 1 FROM attendance WHERE registration_id = ?', (reg['id'],)
    ).fetchone()
    if existing is not None:
        return jsonify({'status': 'duplicate', 'message': 'This ticket has already been checked in.'})

    from flask_login import current_user
    try:
        db.execute(
            'INSERT INTO attendance (registration_id, event_id, checked_in_by) VALUES (?, ?, ?)',
            (reg['id'], reg['event_id'], current_user.id),
        )
        db.commit()
    except Exception:
        db.rollback()
        return jsonify({'status': 'duplicate', 'message': 'This ticket has already been checked in.'})
    return jsonify({'status': 'valid', 'message': 'Check-in recorded.'})


@bp.route('/admin/dashboard')
@role_required('admin')
def admin_dashboard():
    return jsonify({
        'total_events': total_events(),
        'total_registrations': total_registrations(),
        'verified_registrations': total_verified_registrations(),
        'total_attendance': total_attendance(),
        'pending_checkins': pending_checkins(),
        'attendance_percentage': attendance_percentage(),
        'event_stats': event_stats(),
        'department_stats': department_stats(),
    })


@bp.route('/admin/report/export')
@role_required('admin')
def admin_report_export():
    group = request.args.get('group', 'event')
    fmt = request.args.get('format', 'csv')
    if group not in ('event', 'department'):
        abort(400)
    if fmt not in ('csv', 'excel'):
        abort(400)
    rows = export_data(group=group)
    if fmt == 'csv':
        buf = io.StringIO()
        fieldnames = list(rows[0].keys()) if rows else ['Metric', 'Value']
        writer = csv.DictWriter(buf, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)
        buf.seek(0)
        return send_file(io.BytesIO(buf.getvalue().encode('utf-8')),
                         mimetype='text/csv',
                         as_attachment=True,
                         download_name=f'{group}_report.csv')
    else:
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.title = group.title()
        if rows:
            ws.append(list(rows[0].keys()))
            for r in rows:
                ws.append([r[k] for k in rows[0].keys()])
        data = io.BytesIO()
        wb.save(data)
        data.seek(0)
        return send_file(
            data,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=f'{group}_report.xlsx')
