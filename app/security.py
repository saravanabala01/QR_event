"""Security helpers: password hashing, token generation, validation, decorators."""

import hashlib
import re
import secrets
from functools import wraps

from werkzeug.security import check_password_hash, generate_password_hash

EMAIL_RE = re.compile(r'^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$')
MOBILE_RE = re.compile(r'^([6-9]\d{9})$')
REGISTER_RE = re.compile(r'^[A-Z0-9]{5,15}$')


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

def validate_email(email):
    """Return an error message for an invalid email, or None if valid."""
    if not email or not isinstance(email, str) or not email.strip():
        return 'Email is required.'
    if not EMAIL_RE.match(email.strip()):
        return 'Invalid email format.'
    return None


def validate_mobile(mobile):
    if not mobile or not isinstance(mobile, str) or not mobile.strip():
        return 'Mobile number is required.'
    if not MOBILE_RE.match(mobile.strip()):
        return 'Invalid Indian mobile number (must be 10 digits starting with 6-9).'
    return None


def validate_register_number(register_number):
    if not register_number or not isinstance(register_number, str) or not register_number.strip():
        return 'Register number is required.'
    if not REGISTER_RE.match(register_number.strip()):
        return 'Invalid register number format.'
    return None


def validate_required(fields, names):
    """Return an error message for missing required fields, or None."""
    missing = [n for n in names if not (fields.get(n) or '').strip()]
    if missing:
        return 'Missing required fields: ' + ', '.join(missing)
    return None


# ---------------------------------------------------------------------------
# Hashing helpers
# ---------------------------------------------------------------------------

def hash_password(password):
    return generate_password_hash(password)


def check_password(password, password_hash):
    return check_password_hash(password_hash, password)


def generate_token():
    """Generate a cryptographically secure random token (URL-safe)."""
    return secrets.token_urlsafe(32)


def token_hash(token):
    """Return the SHA-256 hex digest of a token."""
    if not isinstance(token, str) or not token:
        raise ValueError('Invalid token')
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


# ---------------------------------------------------------------------------
# Audit helpers
# ---------------------------------------------------------------------------

def audit(action, entity_type=None, entity_id=None, details=None):
    """Insert an audit log entry using the current user (if logged in).

    Callers must never pass credentials, passwords, tokens, or other secrets
    in `details`; audit logs are not encrypted at rest.
    """
    from flask import current_app
    from flask_login import current_user
    from .db import get_db

    user_id = None
    try:
        from flask import has_request_context
        if has_request_context() and current_user is not None and current_user.is_authenticated:
            user_id = current_user.id
    except Exception:
        user_id = None

    db = get_db()
    db.execute(
        'INSERT INTO audit_logs (user_id, action, entity_type, entity_id, details) '
        'VALUES (?, ?, ?, ?, ?)',
        (user_id, action, entity_type, entity_id,
         None if details is None else str(details)),
    )
    db.commit()


# ---------------------------------------------------------------------------
# Route authorization decorators
# ---------------------------------------------------------------------------

def login_required(view):
    """Decorator: require an authenticated user."""
    from functools import wraps
    from flask import redirect, current_app, url_for
    from flask_login import current_user

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for(current_app.login_manager.login_view))
        return view(*args, **kwargs)
    return wrapped


def role_required(*roles):
    """Decorator: require the current user to have one of the given roles."""
    from functools import wraps
    from flask import abort, current_app, redirect, url_for
    from flask_login import current_user

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for(current_app.login_manager.login_view))
            if current_user.role not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def request_view_args():
    from flask import request
    return request.view_args or {}


def organizer_event_required(view):
    """Decorator: ensure the current organizer is assigned to the event
    found in the URL (view_args 'event_id')."""
    from functools import wraps
    from flask import abort, current_app, redirect, url_for
    from flask_login import current_user
    from .services.auth_service import is_organizer_for_event

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for(current_app.login_manager.login_view))
        event_id = request_view_args().get('event_id')
        if event_id is None:
            return view(*args, **kwargs)
        if not is_organizer_for_event(current_user.id, event_id):
            abort(403)
        return view(*args, **kwargs)
    return wrapped
