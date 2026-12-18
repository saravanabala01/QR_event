"""Student registration validation tests."""

from conftest import publish_event, register_student


def test_student_registration_success(app, client, sent_otps):
    event = publish_event(app)
    resp = register_student(client, event['id'])
    assert resp.status_code == 302
    assert '/student/verify' in resp.headers['Location']
    assert len(sent_otps) == 1
    assert sent_otps[0][0] == 'student@example.com'


def test_invalid_email_rejected(app, client):
    event = publish_event(app)
    resp = register_student(client, event['id'], email='not-an-email')
    assert resp.status_code == 200  # form re-rendered with error


def test_invalid_mobile_rejected(app, client):
    event = publish_event(app)
    resp = register_student(client, event['id'], mobile='12345')
    assert resp.status_code == 200


def test_duplicate_registration_rejected(app, client, sent_otps):
    event = publish_event(app)
    first = register_student(client, event['id'])
    assert first.status_code == 302
    second = register_student(client, event['id'])
    assert second.status_code == 200  # duplicate error on form


def test_registration_deadline_enforced(app, client):
    from app.services import event_service
    with app.app_context():
        event = event_service.create_event({
            'title': 'Old event',
            'description': '',
            'venue': 'Hall A',
            'event_date': '2027-01-01 00:00:00',
            'registration_open': '2019-01-01 00:00:00',
            'registration_close': '2020-01-01 00:00:00',
            'max_participants': 10,
        }, None)
        event_service.set_event_status(event['id'], 'published')
    resp = register_student(client, event['id'])
    assert resp.status_code == 302  # redirected back to events with error
    assert '/student/events' in resp.headers['Location']


def test_capacity_enforcement(app, client, sent_otps):
    event = publish_event(app, max_participants=1)
    first = register_student(client, event['id'], email='one@example.com',
                             register_number='22CS101')
    assert first.status_code == 302
    # Verify the first registration over HTTP so it consumes the single seat.
    otp = dict(sent_otps)['one@example.com']
    verify_resp = client.post('/student/verify',
                              data={'email': 'one@example.com', 'otp': otp})
    assert verify_resp.status_code == 302
    second_client = app.test_client()
    second = register_student(second_client, event['id'], email='two@example.com',
                              register_number='22CS102')
    assert second.status_code == 200  # "Event is full." on the form
