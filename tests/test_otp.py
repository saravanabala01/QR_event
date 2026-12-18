"""OTP verification lifecycle tests."""

from conftest import publish_event, register_student


def _get_qr_token(client):
    with client.session_transaction() as sess:
        return sess.get('student_token')


def test_otp_verify_success_creates_token(app, client, sent_otps):
    event = publish_event(app)
    resp = register_student(client, event['id'])
    assert resp.status_code == 302
    otp = sent_otps[0][1]
    assert len(otp) == 6
    resp = client.post('/student/verify', data={'email': 'student@example.com', 'otp': otp})
    assert resp.status_code == 302
    assert '/student/ticket' in resp.headers['Location']
    token = _get_qr_token(client)
    assert token


def test_otp_wrong_code_rejected(app, client, sent_otps):
    event = publish_event(app)
    register_student(client, event['id'])
    resp = client.post('/student/verify',
                       data={'email': 'student@example.com', 'otp': '000000'})
    assert resp.status_code == 200


def test_otp_attempt_limit(app, client, sent_otps):
    event = publish_event(app)
    register_student(client, event['id'])
    for _ in range(5):
        client.post('/student/verify',
                    data={'email': 'student@example.com', 'otp': '000000'})
    # Even the correct code no longer works: OTP was invalidated.
    otp = sent_otps[0][1]
    resp = client.post('/student/verify',
                       data={'email': 'student@example.com', 'otp': otp})
    assert resp.status_code == 200
    assert _get_qr_token(client) is None


def test_otp_expiration(app, client, sent_otps):
    from app.db import get_db
    event = publish_event(app)
    register_student(client, event['id'])
    otp = sent_otps[0][1]
    with app.app_context():
        db = get_db()
        db.execute("UPDATE email_otps SET expires_at = '2000-01-01 00:00:00'")
        db.commit()
    resp = client.post('/student/verify',
                       data={'email': 'student@example.com', 'otp': otp})
    assert resp.status_code == 200
    assert _get_qr_token(client) is None


def test_otp_reuse_blocked(app, client, sent_otps):
    event = publish_event(app)
    register_student(client, event['id'])
    otp = sent_otps[0][1]
    client.post('/student/verify', data={'email': 'student@example.com', 'otp': otp})
    other = app.test_client()
    resp = other.post('/student/verify',
                      data={'email': 'student@example.com', 'otp': otp})
    assert resp.status_code == 200


def test_no_ticket_before_verification(app, client, sent_otps):
    event = publish_event(app)
    register_student(client, event['id'])
    # Session has no token yet.
    assert _get_qr_token(client) is None
    resp = client.get('/student/ticket')
    assert resp.status_code == 302  # redirected to events
