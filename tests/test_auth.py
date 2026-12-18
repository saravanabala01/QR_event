"""Admin and organizer authentication tests."""

from conftest import login


def test_admin_login_success(app, client, admin):
    resp = login(client, 'admin', 'Admin@123')
    assert resp.status_code == 302
    assert '/admin/dashboard' in resp.headers['Location']
    home = client.get('/admin/dashboard')
    assert home.status_code == 200


def test_admin_login_bad_password(app, client, admin):
    resp = login(client, 'admin', 'wrong')
    assert resp.status_code == 200  # form re-rendered


def test_unauthorized_dashboard_redirects(app, client):
    resp = client.get('/admin/dashboard')
    assert resp.status_code == 302
    assert '/admin/login' in resp.headers['Location']


def test_organizer_login_success(app, client, organizer):
    resp = client.post('/organizer/login',
                       data={'username': 'org1', 'password': 'Org@123'})
    assert resp.status_code == 302
    assert '/organizer/dashboard' in resp.headers['Location']
    home = client.get('/organizer/dashboard')
    assert home.status_code == 200


def test_organizer_cannot_access_admin_dashboard(app, client, organizer, admin):
    resp = client.post('/organizer/login',
                       data={'username': 'org1', 'password': 'Org@123'})
    assert resp.status_code == 302
    denied = client.get('/admin/dashboard')
    assert denied.status_code == 403
