"""Configure Gmail SMTP settings in .env using hidden local input.

- Prompts (hidden) for SMTP_USER (Gmail address), SMTP_APP_PASSWORD
  (Google App Password), and SMTP_FROM (defaults to the Gmail address).
- Updates ONLY the three SMTP keys; every other .env line is preserved
  verbatim (SECRET_KEY, DATABASE_PATH, admin settings, etc.).
- Never prints or logs any value, and never asks for the normal Gmail
  password.
- Never starts the server.

Usage:  python setup_smtp.py
"""

import getpass
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV_PATH = ROOT / '.env'

SMTP_KEYS = ('SMTP_USER', 'SMTP_APP_PASSWORD', 'SMTP_FROM')
# Keys that must remain untouched (used for the final presence report only).
PROTECTED_KEYS = ('SECRET_KEY', 'DATABASE_PATH')

EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def _parse_env(text):
    """Return (ordered_keys, values) parsed from .env text. Values are kept in memory only."""
    keys, values = [], {}
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith('#') and '=' in stripped:
            key, value = stripped.split('=', 1)
            key = key.strip()
            if key in ('SMTP_USER', 'SMTP_APP_PASSWORD', 'SMTP_FROM', 'SECRET_KEY', 'DATABASE_PATH'):
                keys.append(key)
                values[key] = value.strip().strip('"').strip("'")
    return keys, values


def _quote(value):
    """Quote a .env value if needed so dotenv parses it back the same way."""
    if value == '' or any(c in value for c in ' \t#"\'$'):
        escaped = (value.replace('\\', '\\\\')
                        .replace('"', '\\"')
                        .replace('\n', '\\n')
                        .replace('\r', '\\r'))
        return '"' + escaped + '"'
    return value


def _prompt_email(label):
    while True:
        value = input(label).strip()
        if not value:
            print('Email address cannot be empty. Please try again.')
            continue
        if not EMAIL_RE.match(value):
            print('That does not look like a valid email address. Please try again.')
            continue
        return value


def _prompt_app_password(label):
    while True:
        value = getpass.getpass(label)
        if not value.strip():
            print('App Password cannot be empty. Please try again.')
            continue
        cleaned = ''.join(value.split())  # Google shows 16 chars with optional spaces
        return cleaned


def _update_env(smtp_user, app_password, smtp_from):
    """Write the three SMTP keys, preserving every other line verbatim."""
    text = ENV_PATH.read_text(encoding='utf-8') if ENV_PATH.exists() else ''
    lines = text.splitlines()
    updates = {
        'SMTP_USER': smtp_user,
        'SMTP_APP_PASSWORD': app_password,
        'SMTP_FROM': smtp_from,
    }

    seen = set()
    out = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith('#') and '=' in stripped:
            key = stripped.split('=', 1)[0].strip()
            if key in updates:
                out.append(key + '=' + _quote(updates[key]))
                seen.add(key)
                continue
        out.append(line)

    missing = [k for k in SMTP_KEYS if k not in seen]
    if missing:
        out.append('')
        out.append('# Gmail SMTP (App Password - never the normal Gmail password)')
        for key in missing:
            out.append(key + '=' + _quote(updates[key]))

    ENV_PATH.write_text('\n'.join(out) + '\n', encoding='utf-8')


def _present_status(env_text, keys):
    """Return {key: 'set'|'missing'} for the requested keys, without values."""
    _, values = _parse_env(env_text)
    return {k: ('set' if values.get(k, '').strip() else 'missing') for k in keys}


def main():
    print('QR Code Event Check-in - Gmail SMTP setup')
    print('Use a Google APP Password (not your normal Gmail password).')
    print('Input is hidden and values are never displayed or logged.')
    print()

    # Ask for the Gmail address first so SMTP_FROM can default to it.
    smtp_user = _prompt_email('Gmail address (SMTP_USER): ')
    app_password = _prompt_app_password('Google App Password (hidden): ')
    smtp_from = input(f'SMTP_FROM (press Enter to use the Gmail address): ').strip() or smtp_user

    _update_env(smtp_user, app_password, smtp_from)
    print('\nSettings saved to .env (all other values preserved).')

    # Presence-only verification (no values).
    env_text = ENV_PATH.read_text(encoding='utf-8')
    status = _present_status(env_text, SMTP_KEYS + PROTECTED_KEYS)
    print('\nVerification (presence only):')
    for key in SMTP_KEYS + PROTECTED_KEYS:
        print(f'  {key}: {status.get(key, "missing")}')
    print('\nDone. Start the app later with: python run.py')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nSetup cancelled. No changes were saved.')
