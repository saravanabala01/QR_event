"""QR token and QR image service.

Only the SHA-256 hash of a token is stored in the database. The raw token
exists only transiently (session for the student, or in the scanned QR
payload) and is never persisted.
"""

import io

import qrcode
from PIL import Image

from ..db import get_db
from ..security import generate_token, token_hash
from ..utils import now_str


def issue_token(registration):
    """Issue a new QR token for a registration.

    Any previous active token for this registration is revoked first
    (used for ticket recovery). Returns the raw token.
    """
    db = get_db()
    db.execute(
        "UPDATE qr_tokens SET status = 'revoked', revoked_at = ? "
        "WHERE registration_id = ? AND status = 'active'",
        (now_str(), registration['id']),
    )
    raw = generate_token()
    db.execute(
        'INSERT INTO qr_tokens (registration_id, token_hash) VALUES (?, ?)',
        (registration['id'], token_hash(raw)),
    )
    db.commit()
    return raw


def revoke_token_for_registration(registration_id):
    """Revoke the active token for a registration (if any)."""
    db = get_db()
    db.execute(
        "UPDATE qr_tokens SET status = 'revoked', revoked_at = ? "
        "WHERE registration_id = ? AND status = 'active'",
        (now_str(), registration_id),
    )
    db.commit()


def find_token_by_hash(token):
    """Look up a qr_tokens row by the SHA-256 hash of a scanned token."""
    db = get_db()
    row = db.execute(
        'SELECT * FROM qr_tokens WHERE token_hash = ?', (token,)
    ).fetchone()
    return row


def find_token_by_string(token):
    """Given a raw scanned token, return the matching qr_tokens row."""
    if not token:
        return None
    return find_token_by_hash(token_hash(token))


def generate_qr_png(token, box_size=4):
    """Generate a QR PNG image (as bytes) for the given raw token."""
    img = qrcode.make(token, version=None, box_size=box_size, border=1)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return buf.getvalue()
