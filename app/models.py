"""Flask-Login user model and loader."""

from flask_login import UserMixin

from .db import get_db


class User(UserMixin):
    def __init__(self, id, username, role, email=None):
        self.id = id
        self.username = username
        self.role = role
        self.email = email

    def get_id(self):
        return str(self.id)


def load_user(user_id):
    """Load a user by id (Flask-Login user_loader callback)."""
    db = get_db()
    row = db.execute('SELECT * FROM users WHERE id = ?', (int(user_id),)).fetchone()
    if row is None:
        return None
    return User(row['id'], row['username'], row['role'], row['email'])
