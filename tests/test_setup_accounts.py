"""Tests for setup_accounts.py — temp DB and temp .env only.

These tests never touch the real database or the real .env file.
"""

import sqlite3

import pytest

import setup_accounts as sa


FAKE_SECRET = 'fake-test-secret-value-not-real'


def _make_db(path, usernames=()):
    con = sqlite3.connect(str(path))
    con.execute(
        'CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT UNIQUE, '
        'password_hash TEXT, role TEXT, email TEXT)'
    )
    for name in usernames:
        con.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, 'x', 'admin')",
            (name,),
        )
    con.commit()
    con.close()
    return path


def _write_env(path, extra=''):
    path.write_text(
        '# test env\n'
        f'SECRET_KEY={FAKE_SECRET}\n'
        'DATABASE_PATH=instance/app.db\n'
        'SMTP_USER=someone@example.com\n'
        + extra,
        encoding='utf-8',
    )
    return path


# --- Issue 1: skipping organizer preserves existing ORGANIZER_* values -----

def test_skip_organizer_preserves_existing_env_values(tmp_path):
    env = _write_env(
        tmp_path / '.env',
        extra='ORGANIZER_USERNAME=oldorg\nORGANIZER_PASSWORD=oldpass\n',
    )
    # Simulate "organizer skipped": updates contain only the new admin.
    sa._update_env({'ADMIN_USERNAME': 'boss', 'ADMIN_PASSWORD': 'pw123'}, env_path=env)
    text = env.read_text(encoding='utf-8')
    assert 'ORGANIZER_USERNAME=oldorg' in text
    assert 'ORGANIZER_PASSWORD=oldpass' in text
    assert f'SECRET_KEY={FAKE_SECRET}' in text


def test_resolve_updates_skipped_organizer_adds_nothing(tmp_path):
    db = tmp_path / 'test.db'  # does not exist yet -> no existing users
    updates = sa.resolve_updates('boss', 'pw123', '', '', db, ask=lambda _p: 'abort')
    assert updates is not None
    assert 'ORGANIZER_USERNAME' not in updates
    assert 'ORGANIZER_PASSWORD' not in updates
    assert updates['ADMIN_USERNAME'] == 'boss'


# --- Unrelated .env settings are preserved ----------------------------------

def test_update_preserves_unrelated_settings(tmp_path):
    env = _write_env(tmp_path / '.env')
    sa._update_env({'ADMIN_USERNAME': 'boss', 'ADMIN_PASSWORD': 'pw123'}, env_path=env)
    text = env.read_text(encoding='utf-8')
    assert f'SECRET_KEY={FAKE_SECRET}' in text
    assert 'DATABASE_PATH=instance/app.db' in text
    assert 'SMTP_USER=someone@example.com' in text
    assert 'ADMIN_USERNAME=boss' in text


# --- Issue 2: existing usernames are detected before writing .env -----------

def test_user_exists_with_temp_db(tmp_path):
    db = _make_db(tmp_path / 'test.db', usernames=['boss'])
    assert sa._user_exists(db, 'boss') is True
    assert sa._user_exists(db, 'newname') is False
    # Missing file -> not existing, and nothing is created.
    missing = tmp_path / 'nope.db'
    assert sa._user_exists(missing, 'boss') is False
    assert not missing.exists()


def test_resolve_updates_aborts_for_existing_admin(tmp_path):
    db = _make_db(tmp_path / 'test.db', usernames=['boss'])
    result = sa.resolve_updates('boss', 'brand-new-pw', '', '', db,
                                ask=lambda _p: 'abort')
    assert result is None


def test_resolve_updates_keep_excludes_existing_admin(tmp_path):
    db = _make_db(tmp_path / 'test.db', usernames=['boss'])
    updates = sa.resolve_updates('boss', 'brand-new-pw', '', '', db,
                                 ask=lambda _p: 'keep')
    assert updates == {}  # admin excluded, organizer skipped


def test_resolve_updates_new_accounts_are_included(tmp_path):
    db = _make_db(tmp_path / 'test.db', usernames=[])
    updates = sa.resolve_updates('boss', 'pw123', 'org1', 'orgpw', db,
                                 ask=lambda _p: 'abort')
    assert updates == {
        'ADMIN_USERNAME': 'boss',
        'ADMIN_PASSWORD': 'pw123',
        'ORGANIZER_USERNAME': 'org1',
        'ORGANIZER_PASSWORD': 'orgpw',
    }


def test_prompt_reasks_until_valid_choice():
    answers = iter(['maybe', '', 'KEEP'])
    decision = sa._prompt_existing_decision(
        lambda _p: next(answers), 'Admin', 'boss')
    assert decision == 'keep'


# --- Secret scrubbing --------------------------------------------------------

def test_scrub_removes_secret_values():
    out = sa._scrub('created with password hunter2\nAdmin created: boss',
                    ['hunter2', ''])
    assert 'hunter2' not in out
    assert '***' in out


# --- End-to-end on temp files: abort leaves temp .env untouched -------------

def test_abort_leaves_temp_env_unchanged(tmp_path):
    env = _write_env(tmp_path / '.env', extra='ADMIN_USERNAME=boss\nADMIN_PASSWORD=oldpw\n')
    before = env.read_text(encoding='utf-8')
    db = _make_db(tmp_path / 'test.db', usernames=['boss'])
    result = sa.resolve_updates('boss', 'newpw', '', '', db, ask=lambda _p: 'abort')
    assert result is None
    assert env.read_text(encoding='utf-8') == before
