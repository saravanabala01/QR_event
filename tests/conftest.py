"""Shared test fixtures for the QR Code Event Check-in System."""

import os
import sys
import tempfile

os.environ.setdefault('SECRET_KEY', 'test-secret-key')
os.environ.setdefault('DATABASE_PATH', os.path.join(tempfile.gettempdir(), 'qr_test.db'))
os.environ.setdefault('SMTP_USER', '')
os.environ.setdefault('SMTP_APP_PASSWORD', '')
os.environ.setdefault('WTF_CSRF_ENABLED', 'false')
os.environ.setdefault('RATELIMIT_ENABLED', 'false')

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pytest

from app import create_app
from app.db import init_db
from app.services.auth_service import create_user, get_user_by_username


@pytest.fixture()
def app(tmp_path):
    """A fresh app instance backed by a temporary SQLite database."""
    application = create_app()
    application.config['DATABASE'] = str(tmp_path / 'test.db')
    application.config['TESTING'] = True
    application.config['WTF_CSRF_ENABLED'] = False
    init_db(application)
    return application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def sent_otps(app, monkeypatch):
    """Capture (email, otp) pairs instead of sending real mail."""
    sent = []
    import app.services.mail_service as mail

    def fake_send(to_email, otp):
        sent.append((to_email, otp))
        return True

    monkeypatch.setattr(mail, 'send_otp_email', fake_send)
    return sent


@pytest.fixture()
def admin(app):
    with app.app_context():
        if get_user_by_username('admin') is None:
            create_user('admin', 'Admin@123', 'admin')
        return get_user_by_username('admin')


@pytest.fixture()
def organizer(app):
    with app.app_context():
        if get_user_by_username('org1') is None:
            create_user('org1', 'Org@123', 'organizer')
        return get_user_by_username('org1')


def publish_event(app, title='Workshop', max_participants=10, registration_close='2999-01-01 00:00:00'):
    """Helper: create and publish an event via the service layer."""
    from app.services import event_service
    with app.app_context():
        event = event_service.create_event({
            'title': title,
            'description': '',
            'venue': 'Hall A',
            'event_date': '2027-01-01 00:00:00',
            'registration_open': '2026-01-01 00:00:00',
            'registration_close': registration_close,
            'max_participants': max_participants,
        }, None)
        event_service.set_event_status(event['id'], 'published')
        return event_service.get_event(event['id'])


def login(client, username, password):
    return client.post('/admin/login', data={'username': username, 'password': password},
                       follow_redirects=False)


def register_student(client, event_id, email='student@example.com',
                     register_number='22CS101', mobile='9876543210'):
    return client.post(f'/student/register/{event_id}', data={
        'event_id': str(event_id),
        'student_name': 'Test Student',
        'register_number': register_number,
        'department': 'Computer Science',
        'academic_year': '3',
        'college_email': email,
        'mobile': mobile,
    }, follow_redirects=False)
