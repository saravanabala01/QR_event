"""Blueprints for the QR Code Based Event Check-in System."""

from .auth_bp import bp as auth_bp
from .student_bp import bp as student_bp
from .admin_bp import bp as admin_bp
from .organizer_bp import bp as organizer_bp
from .api_bp import bp as api_bp


def make_blueprint(name, url_prefix=None):
    from flask import Blueprint
    return Blueprint(name, __name__, url_prefix=url_prefix)
