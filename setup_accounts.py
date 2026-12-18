"""Interactive account setup for the QR Code Based Event Check-in System.

Prompts you (locally) for an admin username/password - and optionally an
organizer username/password - then writes ONLY the chosen values into the
existing .env file. Safety rules:

- Skipping the organizer leaves any existing ORGANIZER_* values in .env
  completely untouched (they are never overwritten with empty values).
- If a username already exists in the database, you are asked how to
  proceed BEFORE anything is written: abort (no changes at all) or keep
  (leave that account's .env values unchanged). create_admin.py never
  updates an existing account's password, so .env is never silently
  changed to a different password than the database holds.
- Existing SECRET_KEY, database and SMTP settings are preserved, and no
  secret value is ever printed.

Afterwards it runs the existing create_admin.py, which creates the
accounts in the database (and skips any username that already exists,
without overwriting it).

Run it from the project folder:
    python setup_accounts.py

Gmail settings are NOT configured by this script - follow README.md.
"""

import getpass
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV_PATH = ROOT / '.env'
ACCOUNT_KEYS = ('ADMIN_USERNAME', 'ADMIN_PASSWORD',
                'ORGANIZER_USERNAME', 'ORGANIZER_PASSWORD')


def _quote(value):
    """Quote a .env value if it contains characters dotenv might misparse."""
    if value == '' or any(c in value for c in ' \t#\"\'$'):
        escaped = (value.replace('\\', '\\\\')
                        .replace('"', '\\"')
                        .replace('\n', '\\n')
                        .replace('\r', '\\r'))
        return '"' + escaped + '"'
    return value


def _get_password(label):
    """Prompt (hidden input) until a non-empty, confirmed password is given."""
    while True:
        pw = getpass.getpass(label)
        if not pw.strip():
            print('Password must not be empty. Please try again.')
            continue
        confirm = getpass.getpass('Confirm password: ')
        if pw != confirm:
            print('Passwords do not match. Please try again.')
            continue
        return pw


def _get_username(label):
    """Prompt until a non-empty username is given."""
    while True:
        name = input(label).strip()
        if name:
            return name
        print('Username must not be empty. Please try again.')


def _read_env_values(env_path):
    """Parse KEY=value pairs from a .env file (values are never printed)."""
    values = {}
    if env_path.exists():
        for line in env_path.read_text(encoding='utf-8').splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith('#') and '=' in stripped:
                key, value = stripped.split('=', 1)
                values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _resolve_db_path(values):
    """Resolve the configured SQLite path (relative paths are rooted at ROOT)."""
    rel = values.get('DATABASE_PATH') or 'instance/app.db'
    path = Path(rel)
    if not path.is_absolute():
        path = ROOT / path
    return path


def _user_exists(db_path, username):
    """Read-only check: does this username already exist in the database?

    A missing database file or users table simply means 'not existing'.
    Nothing is written.
    """
    if not username or not db_path.exists():
        return False
    try:
        con = sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True)
        try:
            row = con.execute(
                'SELECT 1 FROM users WHERE username = ?', (username,)
            ).fetchone()
            return row is not None
        finally:
            con.close()
    except sqlite3.Error:
        return False


def _prompt_existing_decision(ask, label, username):
    """Ask how to proceed when `username` already exists in the database.

    Returns 'abort' (change nothing) or 'keep' (leave this account's .env
    values unchanged). Repeats until a valid answer is given.
    """
    print()
    print(f"An account named '{username}' already exists in the database ({label}).")
    print('create_admin.py will NOT change its password, so saving a different')
    print('password in .env would make .env and the database disagree.')
    while True:
        answer = ask(
            "Type 'abort' to stop without changing .env, or 'keep' to leave "
            f"the {label} .env values unchanged: "
        ).strip().lower()
        if answer in ('abort', 'keep'):
            return answer
        print("Please type 'abort' or 'keep'.")


def resolve_updates(admin_name, admin_pw, org_name, org_pw, db_path, ask=input):
    """Decide which account values may be written to .env.

    Returns:
      - None            -> user chose abort; change nothing.
      - dict of updates -> only accounts that may safely be written
        (new accounts, or existing accounts the user approved).

    An existing account the user chooses to 'keep' is excluded, so its
    current .env values stay untouched. A skipped organizer (org_name
    empty) is likewise excluded, preserving any existing ORGANIZER_*.
    """
    updates = {}

    if _user_exists(db_path, admin_name):
        if _prompt_existing_decision(ask, 'Admin', admin_name) == 'abort':
            return None
        # 'keep': exclude admin credentials from updates entirely.
    else:
        updates['ADMIN_USERNAME'] = admin_name
        updates['ADMIN_PASSWORD'] = admin_pw

    if org_name:
        if _user_exists(db_path, org_name):
            if _prompt_existing_decision(ask, 'Organizer', org_name) == 'abort':
                return None
            # 'keep': exclude organizer credentials from updates entirely.
        else:
            updates['ORGANIZER_USERNAME'] = org_name
            updates['ORGANIZER_PASSWORD'] = org_pw
    # org_name empty (skipped): add nothing -> existing ORGANIZER_* preserved.

    return updates


def _update_env(updates, env_path=None):
    """Write `updates` into the .env file, preserving every other line verbatim.

    Keys absent from `updates` (including existing secrets such as
    SECRET_KEY) are left completely untouched.
    """
    path = env_path if env_path is not None else ENV_PATH
    lines = []
    if path.exists():
        lines = path.read_text(encoding='utf-8').splitlines()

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

    missing = [k for k in ACCOUNT_KEYS if k in updates and k not in seen]
    if missing:
        out.append('')
        out.append('# Initial users (used by: python create_admin.py)')
        for key in missing:
            out.append(key + '=' + _quote(updates[key]))

    path.write_text('\n'.join(out) + '\n', encoding='utf-8')


def _scrub(text, secrets):
    """Remove secret substrings from text destined for display."""
    for secret in secrets:
        if secret:
            text = text.replace(secret, '***')
    return text


def _run_create_admin(secrets_to_scrub=()):
    """Run the existing create_admin.py in the project folder.

    Only its (scrubbed) status output is shown; on failure a generic
    message is printed instead of raw stderr, so no secret can leak.
    """
    print('\nCreating accounts in the database (existing accounts are kept)...')
    result = subprocess.run(
        [sys.executable, 'create_admin.py'],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    output = _scrub(result.stdout or '', secrets_to_scrub).strip()
    if output:
        print(output)
    if result.returncode == 0:
        print('\nDone. You can now start the application with: python run.py')
    else:
        print(f'\ncreate_admin.py failed (exit code {result.returncode}). '
              'No details are shown here to avoid exposing sensitive data. '
              'You can re-run it any time with: python create_admin.py')


def main():
    print('QR Code Event Check-in - account setup')
    print('Passwords are entered hidden and are never shown or printed.')
    print()

    admin_name = _get_username('Admin username: ')
    admin_pw = _get_password('Admin password: ')

    print()
    org_name = input('Organizer username (press Enter to skip): ').strip()
    org_pw = ''
    if org_name:
        org_pw = _get_password('Organizer password: ')

    # Resolve the database path from the existing .env (never printed).
    db_path = _resolve_db_path(_read_env_values(ENV_PATH))

    updates = resolve_updates(admin_name, admin_pw, org_name, org_pw, db_path)
    if updates is None:
        print('\nSetup cancelled. No changes were made to .env.')
        return
    if not updates:
        print('\nNo account values to save (existing accounts kept). '
              'Nothing was changed in .env.')
        return

    _update_env(updates)
    print('\nAccount settings saved to .env '
          '(existing SECRET_KEY, database and SMTP settings unchanged).')

    _run_create_admin(secrets_to_scrub=(admin_pw, org_pw))


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nSetup cancelled. No changes were confirmed.')
