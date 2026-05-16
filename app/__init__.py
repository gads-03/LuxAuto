from flask import Flask, flash, redirect, request, url_for
from flask_login import current_user
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from config import Config
import os

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Please log in to access this page.'


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(app.config['IDENTITY_DOCUMENT_FOLDER'], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from app.routes.cars import cars_bp
    from app.routes.auth import auth_bp
    from app.routes.admin import admin_bp
    from app.routes.auctions import auctions_bp
    from app.routes.fast_auctions import fast_auctions_bp
    from app.routes.ai_chat import ai_chat_bp
    from app.routes.private_collection import private_collection_bp
    from app.routes.account import account_bp

    app.register_blueprint(cars_bp)
    app.register_blueprint(auth_bp,          url_prefix='/auth')
    app.register_blueprint(admin_bp,         url_prefix='/admin')
    app.register_blueprint(auctions_bp)
    app.register_blueprint(fast_auctions_bp)
    app.register_blueprint(ai_chat_bp)
    app.register_blueprint(private_collection_bp)
    app.register_blueprint(account_bp)

    @app.before_request
    def require_verified_session():
        if not current_user.is_authenticated or current_user.can_login():
            return None
        allowed = {
            'auth.verification_sent',
            'auth.resend_verification',
            'auth.verify_email',
            'auth.identity_check',
            'auth.logout',
            'static',
        }
        if request.endpoint in allowed:
            return None
        flash('Please verify your email address before continuing.', 'warning')
        return redirect(url_for('auth.verification_sent'))

    # Exempt AJAX bid endpoint from CSRF (uses custom header instead)
    csrf.exempt(fast_auctions_bp)

    with app.app_context():
        from app import models
        from app.schema import ensure_runtime_schema
        db.create_all()
        ensure_runtime_schema()

    return app


@login_manager.user_loader
def load_user(user_id):
    from app.models import User
    return User.query.get(int(user_id))
