"""Gmail SMTP email service for OTP delivery."""

import logging
import smtplib

from flask import current_app

from ..config import Config

logger = logging.getLogger(__name__)


def send_otp_email(to_email, otp):
    """Send the OTP email via Gmail SMTP (TLS, app password).

    If SMTP is not configured (missing user/app password), the email is
    skipped with a warning so the application remains usable in
    development. Tests should mock this function.
    """
    if not Config.SMTP_USER or not Config.SMTP_APP_PASSWORD:
        logger.warning('SMTP is not configured; OTP email was not sent.')
        return False

    from email.mime.text import MIMEText

    # Google displays App Passwords in groups separated by spaces. Accept
    # either form so a manually edited .env file does not break login.
    smtp_password = ''.join(Config.SMTP_APP_PASSWORD.split())
    if not smtp_password:
        logger.warning('SMTP is not configured; the app password is empty.')
        return False

    subject = 'QR Code Event Check-in - Verification Code'
    body = (
        'Hello,\n\n'
        'Your verification code is: ' + otp + '\n\n'
        'This code expires in 5 minutes.\n\n'
        'If you did not request this, you can safely ignore this email.\n'
    )
    msg = MIMEText(body, 'plain')
    msg['Subject'] = subject
    msg['From'] = Config.SMTP_FROM or Config.SMTP_USER
    msg['To'] = to_email

    try:
        if Config.SMTP_PORT == 465:
            server = smtplib.SMTP_SSL(Config.SMTP_HOST, Config.SMTP_PORT, timeout=15)
        else:
            server = smtplib.SMTP(Config.SMTP_HOST, Config.SMTP_PORT, timeout=15)
            server.starttls()
        with server:
            server.login(Config.SMTP_USER, smtp_password)
            server.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException) as exc:
        # Log the reason for the operator, but never log credentials or the
        # generated OTP itself.
        logger.error('Failed to send OTP email (%s): %s', type(exc).__name__, exc)
        return False
