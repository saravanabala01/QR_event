"""Application factory for the QR Code Based Event Check-in System."""

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from .config import Config
from .db import init_db, close_db
from .extensions import csrf, limiter, login_manager
from .models import load_user


def create_app(config_object=None):
    """Create and configure the Flask application."""
    app = Flask(__name__, template_folder='../templates', static_folder='../static')
    app.config.from_object(Config)
    app.config['DATABASE'] = Config.DATABASE_PATH

    # --- CSRF protection -------------------------------------------------
    csrf.init_app(app)

    # --- Flask-Login -----------------------------------------------------
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login_admin'
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.unauthorized_message = 'You are not authorized to access this page.'
    login_manager.user_loader(load_user)

    # --- Rate limiting ---------------------------------------------------
    limiter.init_app(app)

    # --- Database --------------------------------------------------------
    init_db(app)
    app.teardown_appcontext(close_db)

    if not Config.smtp_configured():
        app.logger.warning(
            'SMTP is not configured (SMTP_USER/SMTP_APP_PASSWORD missing); '
            'OTP emails will not be sent.'
        )

    # --- Error handlers --------------------------------------------------
    @app.errorhandler(HTTPException)
    def handle_http_exception(e):
        return e

    @app.errorhandler(Exception)
    def handle_unexpected_error(e):
        app.logger.exception('Unhandled exception')
        return jsonify({'error': 'Internal server error'}), 500

    @app.route('/')
    def index():
        from flask import redirect, url_for
        return redirect(url_for('student.events'))

    # --- Blueprints ------------------------------------------------------
    from .blueprints import auth_bp, student_bp, admin_bp, organizer_bp, api_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(organizer_bp)
    app.register_blueprint(api_bp)

    return app
