"""Authorization (role and event scoping) tests."""

from conftest import publish_event


def test_organizer_sees_only_assigned_events(app, client, organizer):
    from app.services.auth_service import assign_organizer_to_event
    event_a = publish_event(app, title='Event A')
    event_b = publish_event(app, title='Event B')
    with app.app_context():
        assign_organizer_to_event(organizer['id'], event_a['id'], None)
    client.post('/organizer/login', data={'username': 'org1', 'password': 'Org@123'})
    resp = client.get('/organizer/events')
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert 'Event A' in body
    assert 'Event B' not in body


def test_organizer_blocked_from_unassigned_event_detail(app, client, organizer):
    event = publish_event(app)
    client.post('/organizer/login', data={'username': 'org1', 'password': 'Org@123'})
    resp = client.get(f'/organizer/events/{event["id"]}')
    assert resp.status_code == 403


def test_organizer_blocked_from_unassigned_attendance(app, client, organizer):
    event = publish_event(app)
    client.post('/organizer/login', data={'username': 'org1', 'password': 'Org@123'})
    resp = client.get(f'/organizer/events/{event["id"]}/attendance')
    assert resp.status_code == 403


def test_scan_requires_login(app):
    client = app.test_client()
    resp = client.post('/api/scan', json={'token': 'abc'})
    assert resp.status_code in (302, 401)
