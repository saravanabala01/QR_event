"""Regression tests for event date handling (YYYY-MM-DD vs full datetime).

Uses the temporary test database from conftest; the real database and
existing records are never touched.
"""

from datetime import datetime, timedelta

import pytest

from app.services import event_service, registration_service
from app.utils import parse_dt


def _fields(**overrides):
    fields = {
        'title': 'Date Test Event',
        'description': '',
        'venue': 'Hall A',
        'event_date': '2026-12-27',
        'registration_open': '2026-12-14',
        'registration_close': '2026-12-26',
        'max_participants': 10,
    }
    fields.update(overrides)
    return fields


# --- parse_dt accepts both formats -------------------------------------------

def test_parse_dt_accepts_date_only():
    assert parse_dt('2026-12-27') == datetime(2026, 12, 27, 0, 0, 0)


def test_parse_dt_accepts_full_datetime():
    assert parse_dt('2026-12-27 10:30:45') == datetime(2026, 12, 27, 10, 30, 45)


def test_parse_dt_rejects_garbage():
    with pytest.raises(ValueError):
        parse_dt('27/12/2026')


# --- Creation: date-only input is normalized before saving -------------------

def test_create_with_date_only_values(app):
    with app.app_context():
        event = event_service.create_event(_fields(), None)
        assert event['event_date'] == '2026-12-27 00:00:00'
        assert event['registration_open'] == '2026-12-14 00:00:00'
        assert event['registration_close'] == '2026-12-26 23:59:59'


def test_create_with_full_datetimes_preserved(app):
    with app.app_context():
        event = event_service.create_event(_fields(
            event_date='2026-12-27 10:30:00',
            registration_open='2026-12-14 09:00:00',
            registration_close='2026-12-26 18:45:00',
        ), None)
        assert event['event_date'] == '2026-12-27 10:30:00'
        assert event['registration_open'] == '2026-12-14 09:00:00'
        # Full datetime close time is preserved (not forced to 23:59:59).
        assert event['registration_close'] == '2026-12-26 18:45:00'


# --- Editing: same normalization as creation ---------------------------------

def test_update_with_date_only_values(app):
    with app.app_context():
        event = event_service.create_event(_fields(
            event_date='2027-01-01 10:00:00',
            registration_open='2026-12-01 00:00:00',
            registration_close='2026-12-31 00:00:00',
        ), None)
        updated = event_service.update_event(event['id'], _fields())
        assert updated['event_date'] == '2026-12-27 00:00:00'
        assert updated['registration_open'] == '2026-12-14 00:00:00'
        assert updated['registration_close'] == '2026-12-26 23:59:59'


# --- Registration closes at the END of the selected date ---------------------

def test_registration_open_through_end_of_close_date(app):
    today = datetime.now().strftime('%Y-%m-%d')
    with app.app_context():
        event = event_service.create_event(_fields(
            event_date='2999-01-01',
            registration_open='2020-01-01',
            registration_close=today,
        ), None)
        event_service.set_event_status(event['id'], 'published')
        row = event_service.get_event(event['id'])
        assert row['registration_close'].endswith('23:59:59')
        assert registration_service.event_open_for_registration(row) is None


def test_registration_closed_after_close_date(app):
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    with app.app_context():
        event = event_service.create_event(_fields(
            event_date='2999-01-01',
            registration_open='2020-01-01',
            registration_close=yesterday,
        ), None)
        event_service.set_event_status(event['id'], 'published')
        row = event_service.get_event(event['id'])
        err = registration_service.event_open_for_registration(row)
        assert err == 'Registration deadline has passed.'
