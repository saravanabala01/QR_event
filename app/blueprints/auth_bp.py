"""Authentication blueprint: admin and organizer login/logout."""

from flask import Blueprint, flash, redirect, render_template, request, url_for

from flask_login import login_user, logout_user, current_user

from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import DataRequired

from ..config import Config
from ..extensions import limiter
from ..models import User
from ..security import audit
from ..services.auth_service import authenticate

bp = Blueprint('auth', __name__)


class AdminLoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Log in')


class OrganizerLoginForm(AdminLoginForm):
    pass


def _do_login(user):
    login_user(User(user['id'], user['username'], user['role'], user['email']),
               remember=True)
    audit('login', 'user', user['id'], {'role': user['role']})


@bp.route('/admin/login', methods=['GET', 'POST'])
@limiter.limit("5 per minute")
def login_admin():
    if current_user.is_authenticated:
        return redirect(url_for('admin.dashboard'))
    form = AdminLoginForm()
    if form.validate_on_submit():
        user = authenticate(form.username.data, form.password.data)
        if user is None or user['role'] != 'admin':
            flash('Invalid username or password.', 'error')
        else:
            _do_login(user)
            return redirect(url_for('admin.dashboard'))
    return render_template('admin/login.html', form=form, title='Admin Login')


@bp.route('/organizer/login', methods=['GET', 'POST'])
@limiter.limit("5 per minute")
def login_organizer():
    if current_user.is_authenticated:
        return redirect(url_for('organizer.dashboard'))
    form = OrganizerLoginForm()
    if form.validate_on_submit():
        user = authenticate(form.username.data, form.password.data)
        if user is None or user['role'] != 'organizer':
            flash('Invalid username or password.', 'error')
        else:
            _do_login(user)
            return redirect(url_for('organizer.dashboard'))
    return render_template('organizer/login.html', form=form, title='Organizer Login')


@bp.route('/admin/logout', methods=['POST'])
def logout_admin():
    if current_user.is_authenticated:
        audit('logout', 'user', current_user.id, {'role': current_user.role})
        logout_user()
    return redirect(url_for('auth.login_admin'))


@bp.route('/organizer/logout', methods=['POST'])
def logout_organizer():
    if current_user.is_authenticated:
        audit('logout', 'user', current_user.id, {'role': current_user.role})
        logout_user()
    return redirect(url_for('auth.login_organizer'))


def login_required_view():
    """Redirect to the appropriate login page."""
    from flask_login import current_user
    if not current_user.is_authenticated:
        return redirect(url_for('auth.login_admin'))
    return None
