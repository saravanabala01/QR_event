"""Database helpers: connection management and schema initialization."""

import sqlite3
from pathlib import Path

from flask import g, current_app

BASE_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = BASE_DIR / 'schema.sql'


def get_db():
    """Return a per-request SQLite connection with Row factory."""
    if 'db' not in g:
        import os
        db_path = current_app.config['DATABASE']
        db_dir = os.path.dirname(db_path)
        if db_dir and not os.path.isdir(db_dir):
            os.makedirs(db_dir, exist_ok=True)
        g.db = sqlite3.connect(db_path)
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys = ON')
    return g.db


def close_db(e=None):
    """Close the request-scoped database connection."""
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db(app):
    """Execute schema.sql to initialize (or update) the database."""
    with app.app_context():
        db = get_db()
        with open(SCHEMA_PATH, 'r', encoding='utf-8') as f:
            db.executescript(f.read())
        db.commit()
    return app
