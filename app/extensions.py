"""Extension singletons."""

from flask import request
from flask_limiter import Limiter
from flask_login import LoginManager
from flask_wtf import CSRFProtect

csrf = CSRFProtect()
limiter = Limiter(key_func=lambda: request.remote_addr)
login_manager = LoginManager()
