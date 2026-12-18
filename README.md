# QR Code Based Event Check-in System

A full-stack Flask web application for college events. Students register
without an account, verify their college email with a 6-digit OTP, and
receive a unique QR ticket. Organizers scan QR tickets to record
attendance. Admins manage events, organizers, registrations, and reports.

## Features

- **Student portal** (no account): browse published events, register,
  verify email via OTP, download QR ticket, recover a lost ticket.
- **Admin portal**: dashboard statistics and charts, event CRUD with
  publish/unpublish/close, registration search/edit, organizer management
  and event assignment, audit logs, CSV/Excel report exports.
- **Organizer portal**: assigned events only, camera QR scanner
  (html5-qrcode) with a manual-entry fallback, attendance history.
- QR tickets: only SHA-256 token hashes are stored; recovery revokes the
  old ticket and issues a new one. Duplicate check-ins are prevented by a
  unique attendance constraint.
- Security: hashed passwords (Werkzeug), role-based authorization,
  event-scoped organizer access, CSRF protection (Flask-WTF), rate
  limiting (Flask-Limiter), parameterized SQL, hashed OTPs/tokens,
  env-based secrets, audit logging.
- Attendance percentage = attended / email-verified registrations × 100.

## Tech stack

Python 3.12, Flask 3, SQLite (built-in `sqlite3`), Jinja2 templates,
Chart.js (vendored), html5-qrcode (vendored), qrcode + Pillow,
openpyxl, Flask-WTF / Flask-Login / Flask-Limiter, pytest.

## Setup (Windows)

```powershell
python --version          # Python 3.12+
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env    # then edit .env
```

### Configure `.env`

Copy `.env.example` to `.env` and fill in at least `SECRET_KEY`.
Use a long random value; never commit `.env`.

### Gmail verification email (OTP)

Registration emails are sent through Gmail SMTP with TLS and **App
Password** authentication — never use your normal Gmail password:

1. Enable 2-Step Verification on the Google account.
2. Create an App Password: https://myaccount.google.com/apppasswords
   (requires a Google account with 2-Step Verification enabled).
3. In `.env` set `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`,
   `SMTP_USER` = the Gmail address, `SMTP_APP_PASSWORD` = the 16-character
   App Password (remove spaces), `SMTP_FROM` = sender address.
4. If SMTP is left unconfigured, the app still runs and skips sending
   (a warning is logged); OTPs are only usable when mail is configured.

### Create accounts and run

```powershell
# set the initial credentials in .env (ADMIN_USERNAME / ADMIN_PASSWORD,
# optionally ORGANIZER_USERNAME / ORGANIZER_PASSWORD), then:
python create_admin.py
python run.py
```

The server listens on `http://127.0.0.1:5000`. The database is created
automatically at `instance/app.db` on first startup.

## Run the tests

```powershell
python -m pytest tests -q
```

Tests use a temporary database and mock SMTP (no real email is sent).

## Project structure

```
QR_code/
  run.py                  entry point
  create_admin.py         seed admin/organizer from env vars
  requirements.txt
  .env.example
  schema.sql              SQLite schema
  app/
    __init__.py           app factory (extensions, blueprints, errors)
    config.py  db.py  security.py  models.py  utils.py  extensions.py
    blueprints/           auth_bp, student_bp, admin_bp, organizer_bp, api_bp
    services/             auth, event, registration, otp, mail, qr, report
  templates/              base layout + student/admin/organizer pages
  static/                 css/style.css, js/*.js, lib/ (chart.js, html5-qrcode)
  tests/                  pytest suite
```

## Database tables

`users`, `events`, `registrations`, `email_otps`, `qr_tokens`,
`attendance`, `organizer_events`, `audit_logs` — see `schema.sql`.
Foreign keys, unique constraints (duplicate registration/attendance
prevention, one active QR ticket per registration) and indexes are
declared in the schema.

## Notes and limitations

- The organizer camera scanner requires a secure context (HTTPS or
  localhost) for camera access; a manual ticket-code fallback is provided.
- Sessions are cookie-based; regenerate `SECRET_KEY` for production.
- Gmail delivery depends on the App Password setup above; automated
  tests mock SMTP.

## Production deployment

- Run behind a production WSGI server (gunicorn/waitress), not Flask's dev server.
- Set `SESSION_COOKIE_SECURE=true` and `REMEMBER_COOKIE_SECURE=true` when serving over HTTPS.
- Regenerate `SECRET_KEY` for production; never reuse the development value.
- Use Redis for `RATELIMIT_STORAGE_URI` (e.g. `redis://localhost:6379/0`) instead of
  `memory://` when running multiple workers; in-memory limits are per-process.
- Configure Gmail SMTP with a 16-character App Password (2-Step Verification required);
  OTP emails are silently skipped if `SMTP_USER`/`SMTP_APP_PASSWORD` are unset.
- Stale pending registrations older than `PENDING_REGISTRATION_EXPIRY_MINUTES` (default 60)
  are auto-cancelled on each registration attempt, releasing capacity. A scheduled job can
  also invoke the cleanup independently if desired.
