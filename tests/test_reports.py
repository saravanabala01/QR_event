"""Dashboard calculations and CSV/Excel export tests."""

from conftest import publish_event, register_student, login


def _verify_student(app, client, sent_otps, event, email, register_number):
    resp = register_student(client, event['id'], email=email,
                            register_number=register_number)
    assert resp.status_code == 302
    otp = dict(sent_otps)[email]
    client.post('/student/verify', data={'email': email, 'otp': otp})


def test_dashboard_json_calculations(app, client, admin, sent_otps):
    event = publish_event(app)
    _verify_student(app, client, sent_otps, event, 'a@example.com', '22CS101')
    _verify_student(app, client, sent_otps, event, 'b@example.com', '22CS102')
    login(client, 'admin', 'Admin@123')
    resp = client.get('/api/admin/dashboard')
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['total_events'] == 1
    assert data['total_registrations'] == 2
    assert data['verified_registrations'] == 2
    assert data['total_attendance'] == 0
    assert data['pending_checkins'] == 2
    assert data['attendance_percentage'] == 0.0


def test_csv_export(app, client, admin):
    event = publish_event(app)
    register_student(client, event['id'])
    login(client, 'admin', 'Admin@123')
    resp = client.get('/api/admin/report/export?format=csv&group=event')
    assert resp.status_code == 200
    assert 'text/csv' in resp.headers['Content-Type']
    body = resp.get_data(as_text=True)
    assert 'Total Registrations' in body


def test_excel_export(app, client, admin):
    publish_event(app)
    login(client, 'admin', 'Admin@123')
    resp = client.get('/api/admin/report/export?format=excel&group=event')
    assert resp.status_code == 200
    assert 'spreadsheetml' in resp.headers['Content-Type']


def test_export_requires_admin(app, client, organizer):
    client.post('/organizer/login', data={'username': 'org1', 'password': 'Org@123'})
    resp = client.get('/api/admin/report/export?format=csv&group=event')
    assert resp.status_code == 403
