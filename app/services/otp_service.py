"""OTP generation, storage (hashed) and verification service."""

import hmac
import secrets
from datetime import timedelta

from flask import session

from ..db import get_db
from ..security import token_hash, audit
from ..utils import now_str, parse_dt, is_expired


def generate_otp():
    """Generate a random six-digit OTP."""
    return f"{secrets.randbelow(900000) + 100000:06d}"


def create_otp(registration):
    """Create a new OTP for a registration (invalidating previous ones).

    Returns (otp, mail_sent) where mail_sent is the boolean result of
    send_otp_email(). The caller decides how to surface mail failure.
    """
    db = get_db()
    db.execute('DELETE FROM email_otps WHERE registration_id = ?', (registration['id'],))
    otp = generate_otp()
    expires_at = (parse_dt(now_str()) + timedelta(minutes=5)).strftime('%Y-%m-%d %H:%M:%S')
    db.execute(
        'INSERT INTO email_otps (registration_id, email, otp_hash, expires_at, attempts, max_attempts, consumed) '
        'VALUES (?, ?, ?, ?, 0, ?, 0)',
        (registration['id'], registration['college_email'], token_hash(otp), expires_at, 5),
    )
    db.commit()
    from .mail_service import send_otp_email
    mail_sent = send_otp_email(registration['college_email'], otp)
    audit('otp.create', 'email_otp', registration['id'],
          {'email': registration['college_email']})
    return otp, mail_sent


def resend_otp(email):
    """Create a fresh OTP for the pending registration with the given email."""
    db = get_db()
    row = db.execute(
        "SELECT * FROM registrations WHERE college_email = ? AND status = 'pending' ORDER BY id DESC LIMIT 1",
        (email,),
    ).fetchone()
    if row is None:
        return None, 'No pending registration found for this email.'
    _, mail_sent = create_otp(row)
    return row, None, mail_sent


def verify_otp(email, otp):
    """Verify an OTP for the given email.

    Returns (registration, None) on success or (None, error_message).
    """
    db = get_db()
    row = db.execute(
        'SELECT * FROM email_otps WHERE email = ? AND consumed = 0 ORDER BY id DESC LIMIT 1',
        (email,),
    ).fetchone()
    if row is None:
        return None, 'No OTP is pending for this email.'

    if is_expired(row['expires_at']):
        db.execute('DELETE FROM email_otps WHERE id = ?', (row['id'],))
        db.commit()
        return None, 'OTP has expired. Please request a new one.'

    if not hmac.compare_digest(row['otp_hash'], token_hash(otp)):
        attempts = row['attempts'] + 1
        if attempts >= row['max_attempts']:
            # Too many incorrect attempts: invalidate the OTP.
            db.execute('DELETE FROM email_otps WHERE id = ?', (row['id'],))
            db.commit()
            return None, 'Too many incorrect OTP attempts. Please request a new one.'
        db.execute('UPDATE email_otps SET attempts = ? WHERE id = ?', (attempts, row['id']))
        db.commit()
        return None, 'Incorrect OTP. Please try again.'

    # Correct OTP: consume it.
    db.execute('UPDATE email_otps SET consumed = 1 WHERE id = ?', (row['id'],))
    registration = db.execute(
        'SELECT * FROM registrations WHERE id = ?', (row['registration_id'],)
    ).fetchone()
    db.execute(
        "UPDATE registrations SET status = 'verified', verified_at = ? WHERE id = ?",
        (now_str(), registration['id']),
    )
    db.commit()

    # Issue (or re-issue) the QR ticket: revoke any previous token
    # (recovery) and create a new one.
    from .qr_service import issue_token
    raw_token = issue_token(registration)

    # Keep the raw token only in the (signed) session so the ticket
    # can be displayed/downloaded. It is never stored in the database.
    session['student_reg_id'] = registration['id']
    session['student_email'] = registration['college_email']
    session['student_token'] = raw_token

    audit('otp.verify', 'registration', registration['id'],
          {'email': email})
    return registration, None
