"""Admin blueprint: dashboard, event management, registrations,
registration editing, organizer management and audit logs."""

from flask import Blueprint, flash, redirect, render_template, request, url_for, abort
from flask_login import current_user

from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, IntegerField, SubmitField
from wtforms.validators import DataRequired, NumberRange

from ..security import role_required
from ..services import event_service, registration_service, auth_service
from ..services.report_service import (total_events, total_registrations,
                                        total_verified_registrations,
                                        total_attendance, pending_checkins,
                                        attendance_percentage)

bp = Blueprint('admin', __name__, url_prefix='/admin')


class EventForm(FlaskForm):
    title = StringField('Event title', validators=[DataRequired()])
    description = TextAreaField('Description')
    venue = StringField('Venue')
    event_date = StringField('Event date (YYYY-MM-DD)')
    registration_open = StringField('Registration open date (YYYY-MM-DD)')
    registration_close = StringField('Registration close date (YYYY-MM-DD)')
    max_participants = IntegerField('Max participants', validators=[NumberRange(min=1)])
    submit = SubmitField('Save event')


class RegistrationEditForm(FlaskForm):
    student_name = StringField('Student name', validators=[DataRequired()])
    register_number = StringField('Register number', validators=[DataRequired()])
    department = StringField('Department', validators=[DataRequired()])
    academic_year = StringField('Academic year', validators=[DataRequired()])
    college_email = StringField('College email', validators=[DataRequired()])
    mobile = StringField('Mobile number', validators=[DataRequired()])
    submit = SubmitField('Save changes')


@bp.route('/dashboard')
@role_required('admin')
def dashboard():
    stats = {
        'total_events': total_events(),
        'total_registrations': total_registrations(),
        'verified_registrations': total_verified_registrations(),
        'total_attendance': total_attendance(),
        'pending_checkins': pending_checkins(),
        'attendance_percentage': attendance_percentage(),
    }
    return render_template('admin/dashboard.html', stats=stats,
                           event_stats=event_stats_data(), dept_stats=department_stats_data())


def event_stats_data():
    from ..services.report_service import event_stats
    return event_stats()


def department_stats_data():
    from ..services.report_service import department_stats
    return department_stats()


@bp.route('/events')
@role_required('admin')
def events():
    search = request.args.get('search', '').strip()
    status = request.args.get('status', '')
    sort = request.args.get('sort', 'created')
    events = event_service.list_events(status=status or None, search=search or None, sort=sort)
    return render_template('admin/events.html', events=events, search=search, status=status, sort=sort)


@bp.route('/events/new', methods=['GET'])
@role_required('admin')
def event_new():
    return render_template('admin/event_form.html', form=EventForm(), action=url_for('admin.event_create'))


@bp.route('/events', methods=['POST'])
@role_required('admin')
def event_create():
    form = EventForm()
    if form.validate_on_submit():
        try:
            event_service.create_event({
                'title': form.title.data,
                'description': form.description.data or '',
                'venue': form.venue.data or '',
                'event_date': form.event_date.data or '',
                'registration_open': form.registration_open.data or '',
                'registration_close': form.registration_close.data or '',
                'max_participants': form.max_participants.data,
            }, current_user.id)
            flash('Event created.', 'success')
            return redirect(url_for('admin.events'))
        except ValueError as e:
            flash(str(e), 'error')
    return render_template('admin/event_form.html', form=form,
                           action=url_for('admin.event_create'))


@bp.route('/events/<int:event_id>/edit', methods=['GET'])
@role_required('admin')
def event_edit(event_id):
    event = event_service.get_event(event_id)
    if event is None:
        abort(404)
    form = EventForm(data={
        'title': event['title'],
        'description': event['description'],
        'venue': event['venue'] or '',
        'event_date': event['event_date'] or '',
        'registration_open': event['registration_open'] or '',
        'registration_close': event['registration_close'] or '',
        'max_participants': event['max_participants'],
    })
    return render_template('admin/event_form.html', form=form,
                           action=url_for('admin.event_update', event_id=event_id))


@bp.route('/events/<int:event_id>', methods=['POST'])
@role_required('admin')
def event_update(event_id):
    form = EventForm()
    if form.validate_on_submit():
        try:
            event_service.update_event(event_id, {
                'title': form.title.data,
                'description': form.description.data or '',
                'venue': form.venue.data or '',
                'event_date': form.event_date.data or '',
                'registration_open': form.registration_open.data or '',
                'registration_close': form.registration_close.data or '',
                'max_participants': form.max_participants.data,
            })
            flash('Event updated.', 'success')
            return redirect(url_for('admin.events'))
        except ValueError as e:
            flash(str(e), 'error')
    return render_template('admin/event_form.html', form=form,
                           action=url_for('admin.event_update', event_id=event_id))


@bp.route('/events/<int:event_id>/delete', methods=['POST'])
@role_required('admin')
def event_delete(event_id):
    event_service.delete_event(event_id)
    flash('Event deleted.', 'success')
    return redirect(url_for('admin.events'))


@bp.route('/events/<int:event_id>/publish', methods=['POST'])
@role_required('admin')
def event_publish(event_id):
    event_service.set_event_status(event_id, 'published')
    flash('Event published.', 'success')
    return redirect(url_for('admin.events'))


@bp.route('/events/<int:event_id>/unpublish', methods=['POST'])
@role_required('admin')
def event_unpublish(event_id):
    event_service.set_event_status(event_id, 'draft')
    flash('Event unpublished.', 'success')
    return redirect(url_for('admin.events'))


@bp.route('/events/<int:event_id>/close', methods=['POST'])
@role_required('admin')
def event_close(event_id):
    event_service.set_event_status(event_id, 'closed')
    flash('Event closed.', 'success')
    return redirect(url_for('admin.events'))


@bp.route('/events/<int:event_id>')
@role_required('admin')
def event_detail(event_id):
    event = event_service.get_event(event_id)
    if event is None:
        abort(404)
    regs = registration_service.get_registrations_for_event(event_id)
    att = attendance_for_event(event_id)
    return render_template('admin/event_detail.html', event=event, regs=regs, attendance=att)


def attendance_for_event(event_id):
    from ..db import get_db
    db = get_db()
    rows = db.execute(
        'SELECT a.*, r.student_name FROM attendance a JOIN registrations r ON r.id = a.registration_id '
        'WHERE a.event_id = ? ORDER BY a.checked_in_at', (event_id,),
    ).fetchall()
    return [dict(r) for r in rows]


@bp.route('/registrations')
@role_required('admin')
def registrations():
    search = request.args.get('search', '').strip()
    status = request.args.get('status', '')
    event_id = request.args.get('event_id', '')
    department = request.args.get('department', '')
    regs = registration_service.list_registrations(
        event_id=int(event_id) if event_id else None,
        status=status or None,
        search=search or None,
        department=department or None,
    )
    return render_template('admin/registrations.html', regs=regs, search=search,
                           status=status, event_id=event_id, department=department)


@bp.route('/registrations/<int:registration_id>/edit', methods=['GET'])
@role_required('admin')
def registration_edit(registration_id):
    reg = registration_service.get_registration(registration_id)
    if reg is None:
        abort(404)
    form = RegistrationEditForm(data={
        'student_name': reg['student_name'],
        'register_number': reg['register_number'],
        'department': reg['department'],
        'academic_year': reg['academic_year'],
        'college_email': reg['college_email'],
        'mobile': reg['mobile'],
    })
    return render_template('admin/registration_edit.html', form=form, reg=reg,
                           action=url_for('admin.registration_update', registration_id=registration_id))


@bp.route('/registrations/<int:registration_id>', methods=['POST'])
@role_required('admin')
def registration_update(registration_id):
    form = RegistrationEditForm()
    if form.validate_on_submit():
        try:
            registration_service.update_registration(registration_id, {
                'student_name': form.student_name.data,
                'register_number': form.register_number.data,
                'department': form.department.data,
                'academic_year': form.academic_year.data,
                'college_email': form.college_email.data,
                'mobile': form.mobile.data,
            })
            flash('Registration updated.', 'success')
            return redirect(url_for('admin.registrations'))
        except registration_service.ValidationError as e:
            flash(str(e), 'error')
    return render_template('admin/registration_edit.html', form=form,
                           reg=registration_service.get_registration(registration_id),
                           action=url_for('admin.registration_update', registration_id=registration_id))


@bp.route('/organizers')
@role_required('admin')
def organizers():
    users = auth_service.get_users(role='organizer')
    data = []
    for u in users:
        ids = auth_service.get_organizer_events(u['id'])
        data.append({'user': u, 'event_ids': ids})
    events = event_service.list_events()
    return render_template('admin/organizers.html', users=data, events=events,
                           form=OrganizerForm())


class OrganizerForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = StringField('Password', validators=[DataRequired()])
    email = StringField('Email (optional)')
    submit = SubmitField('Create organizer')


@bp.route('/organizers', methods=['POST'])
@role_required('admin')
def organizer_create():
    form = OrganizerForm()
    if form.validate_on_submit():
        auth_service.create_user(form.username.data.strip(), form.password.data, 'organizer',
                                  form.email.data.strip() or None)
        flash('Organizer created.', 'success')
        return redirect(url_for('admin.organizers'))
    flash('Username and password are required.', 'error')
    return redirect(url_for('admin.organizers'))


@bp.route('/organizers/assign', methods=['POST'])
@role_required('admin')
def organizer_assign():
    organizer_id = request.form.get('organizer_id', type=int)
    event_id = request.form.get('event_id', type=int)
    if organizer_id is None or event_id is None:
        flash('Organizer and event are required.', 'error')
        return redirect(url_for('admin.organizers'))
    auth_service.assign_organizer_to_event(organizer_id, event_id, current_user.id)
    flash('Organizer assigned to event.', 'success')
    return redirect(url_for('admin.organizers'))


@bp.route('/organizers/unassign', methods=['POST'])
@role_required('admin')
def organizer_unassign():
    organizer_id = request.form.get('organizer_id', type=int)
    event_id = request.form.get('event_id', type=int)
    if organizer_id is None or event_id is None:
        flash('Organizer and event are required.', 'error')
        return redirect(url_for('admin.organizers'))
    auth_service.remove_organizer_from_event(organizer_id, event_id)
    flash('Organizer unassigned.', 'success')
    return redirect(url_for('admin.organizers'))


@bp.route('/audit')
@role_required('admin')
def audit_logs():
    from ..db import get_db
    db = get_db()
    rows = db.execute('SELECT * FROM audit_logs ORDER BY id DESC LIMIT 200').fetchall()
    return render_template('admin/audit.html', logs=rows)
