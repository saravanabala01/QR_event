"""Student blueprint: event browsing, registration, OTP verification,
ticket display/download and ticket recovery."""

from flask import Blueprint, flash, redirect, render_template, request, url_for, session

from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField
from wtforms.validators import DataRequired

from ..extensions import limiter
from ..services import registration_service
from ..services import otp_service
from ..services.qr_service import generate_qr_png

bp = Blueprint('student', __name__, url_prefix='/student')


class StudentRegisterForm(FlaskForm):
    event_id = StringField('Event', validators=[DataRequired()])
    student_name = StringField('Student name', validators=[DataRequired()])
    register_number = StringField('Register number', validators=[DataRequired()])
    department = StringField('Department', validators=[DataRequired()])
    academic_year = StringField('Academic year', validators=[DataRequired()])
    college_email = StringField('College email', validators=[DataRequired()])
    mobile = StringField('Mobile number', validators=[DataRequired()])
    submit = SubmitField('Register')


class VerifyOtpForm(FlaskForm):
    email = StringField('College email', validators=[DataRequired()])
    otp = StringField('6-digit code', validators=[DataRequired()])
    submit = SubmitField('Verify OTP')


class RecoverForm(FlaskForm):
    email = StringField('College email', validators=[DataRequired()])
    submit = SubmitField('Request new ticket')


def _open_events():
    """Events that are published and whose registration is still open."""
    from ..services.event_service import list_events
    from ..utils import parse_dt
    events = list_events()
    result = []
    for e in events:
        if e['status'] != 'published':
            continue
        if e['registration_close'] and parse_dt(e['registration_close']) < parse_dt(_now()):
            continue
        result.append(e)
    return result


def _now():
    from ..utils import now_str
    return now_str()


@bp.route('/events')
def events():
    events = _open_events()
    return render_template('student/events.html', events=events)


@bp.route('/register/<int:event_id>', methods=['GET', 'POST'])
def register(event_id):
    event = registration_service.get_event(event_id)
    if event is None:
        return render_template('student/events.html', events=_open_events()), 404
    err = registration_service.event_open_for_registration(event)
    if err:
        flash(err, 'error')
        return redirect(url_for('student.events'))
    form = StudentRegisterForm()
    if form.validate_on_submit():
        try:
            reg = registration_service.create_registration(event_id, {
                'student_name': form.student_name.data,
                'register_number': form.register_number.data,
                'department': form.department.data,
                'academic_year': form.academic_year.data,
                'college_email': form.college_email.data,
                'mobile': form.mobile.data,
            })
        except registration_service.ValidationError as e:
            flash(str(e), 'error')
            return render_template('student/register.html', form=form, event=event)
        # Registration created (pending). Send OTP.
        otp, mail_sent = otp_service.create_otp(reg)
        if mail_sent:
            flash('Registration received. Check your email for the verification code.', 'success')
        else:
            flash(
                'Registration saved, but the verification email could not be sent. '
                'SMTP may not be configured. Use "Resend code" or contact an administrator.',
                'warning',
            )
        return redirect(url_for('student.verify', email=reg['college_email']))
    return render_template('student/register.html', form=form, event=event)


@bp.route('/verify', methods=['GET', 'POST'])
@limiter.limit("10 per minute")
def verify():
    form = VerifyOtpForm()
    if form.validate_on_submit():
        reg, err = otp_service.verify_otp(form.email.data.strip(), form.otp.data.strip())
        if err:
            flash(err, 'error')
        else:
            flash('Email verified successfully. Your QR ticket is ready.', 'success')
            return redirect(url_for('student.ticket'))
    email = request.args.get('email', '')
    return render_template('student/verify.html', form=form, email=email)


@bp.route('/resend-otp', methods=['GET'])
def resend_otp():
    email = request.args.get('email', '').strip()
    if not email:
        flash('Email is required.', 'error')
        return redirect(url_for('student.verify'))
    reg, err, mail_sent = otp_service.resend_otp(email)
    if err:
        flash(err, 'error')
    elif not mail_sent:
        flash(
            'A new verification code was generated, but the email could not be sent. '
            'Check the SMTP settings or contact an administrator.',
            'warning',
        )
    else:
        flash('A new verification code has been sent to your email.', 'success')
    return redirect(url_for('student.verify', email=email))


@bp.route('/ticket')
def ticket():
    if 'student_token' not in session:
        flash('Please verify your email first to view your ticket.', 'info')
        return redirect(url_for('student.events'))
    from ..services.registration_service import get_registration
    reg = get_registration(session['student_reg_id'])
    if reg is None:
        return render_template('student/events.html', events=_open_events())
    from ..services.event_service import get_event
    event = get_event(reg['event_id'])
    import base64
    png = generate_qr_png(session['student_token'])
    qr_data_uri = 'data:image/png;base64,' + base64.b64encode(png).decode('ascii')
    return render_template('student/ticket.html', reg=reg, event=event,
                           qr_data_uri=qr_data_uri)


@bp.route('/ticket/download')
def download():
    if 'student_token' not in session:
        return '', 404
    png = generate_qr_png(session['student_token'])
    from flask import Response
    return Response(png, mimetype='image/png', headers={
        'Content-Disposition': 'attachment; filename="qr_ticket.png"'})


@bp.route('/recover', methods=['GET', 'POST'])
def recover():
    form = RecoverForm()
    if form.validate_on_submit():
        email = form.email.data.strip()
        reg = registration_service.get_registration_by_email(email)
        if reg is None:
            flash('No registration found for this email.', 'error')
        elif reg['status'] != 'verified':
            flash('This registration is not verified yet.', 'error')
        else:
            otp, mail_sent = otp_service.create_otp(reg)
            if mail_sent:
                flash('A new verification code has been sent to your email. Verify it to receive a new ticket.', 'success')
            else:
                flash(
                    'A new verification code was generated, but the email could not be sent. '
                    'SMTP may not be configured. Use "Resend code" or contact an administrator.',
                    'warning',
                )
        return redirect(url_for('student.verify', email=email))
    return render_template('student/recover.html', form=form)


@bp.route('/registrations')
def registrations():
    email = session.get('student_email')
    regs = []
    if email:
        from ..services.registration_service import list_registrations
        regs = list_registrations(search=email)
    return render_template('student/my_registrations.html', regs=regs)
