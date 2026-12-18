"""QR generation, scan validation, duplicate check-in and recovery tests."""

from conftest import publish_event, register_student


def _verified_token_and_student(app, client, sent_otps, event,
                                email='student@example.com',
                                register_number='22CS101'):
    resp = register_student(client, event['id'], email=email,
                            register_number=register_number)
    assert resp.status_code == 302
    otp = dict(sent_otps)[email]
    resp = client.post('/student/verify', data={'email': email, 'otp': otp})
    assert resp.status_code == 302
    with client.session_transaction() as sess:
        return sess.get('student_token')


def _scan(org_client, token):
    return org_client.post('/api/scan', json={'token': token})


def test_qr_generation_contains_no_personal_info(app, client, sent_otps):
    event = publish_event(app)
    token = _verified_token_and_student(app, client, sent_otps, event)
    assert token
    assert 'student@example.com' not in token
    # Stored QR token row must only contain a hash, not the raw token.
    from app.db import get_db
    with app.app_context():
        row = get_db().execute('SELECT token_hash FROM qr_tokens').fetchone()
    assert row is not None
    assert row['token_hash'] != token
    assert len(row['token_hash']) == 64  # sha-256 hex


def test_valid_scan_marks_attendance_once(app, client, organizer, sent_otps):
    from app.services.auth_service import assign_organizer_to_event
    event = publish_event(app)
    with app.app_context():
        assign_organizer_to_event(organizer['id'], event['id'], None)
    token = _verified_token_and_student(app, client, sent_otps, event)
    org_client = app.test_client()
    org_client.post('/organizer/login', data={'username': 'org1', 'password': 'Org@123'})
    resp = _scan(org_client, token)
    assert resp.status_code == 200
    assert resp.get_json()['status'] == 'valid'
    again = _scan(org_client, token)
    assert again.get_json()['status'] == 'duplicate'


def test_invalid_scan_rejected(app, client, organizer):
    event = publish_event(app)
    org_client = app.test_client()
    org_client.post('/organizer/login', data={'username': 'org1', 'password': 'Org@123'})
    resp = _scan(org_client, 'not-a-real-token')
    assert resp.get_json()['status'] == 'invalid'


def test_ticket_recovery_revokes_old_token(app, client, organizer, sent_otps):
    from app.services.auth_service import assign_organizer_to_event
    event = publish_event(app)
    with app.app_context():
        assign_organizer_to_event(organizer['id'], event['id'], None)
    old_token = _verified_token_and_student(app, client, sent_otps, event)

    # Recovery: request a fresh OTP for the verified email, then verify it.
    recover_resp = client.post('/student/recover', data={'email': 'student@example.com'},
                               follow_redirects=True)
    assert recover_resp.status_code == 200
    new_otp = sent_otps[-1][1]
    verify_resp = client.post('/student/verify',
                              data={'email': 'student@example.com', 'otp': new_otp})
    assert verify_resp.status_code == 302
    with client.session_transaction() as sess:
        new_token = sess.get('student_token')
    assert new_token and new_token != old_token

    org_client = app.test_client()
    org_client.post('/organizer/login', data={'username': 'org1', 'password': 'Org@123'})
    old_scan = _scan(org_client, old_token)
    assert old_scan.get_json()['status'] == 'revoked'
    new_scan = _scan(org_client, new_token)
    assert new_scan.get_json()['status'] == 'valid'
