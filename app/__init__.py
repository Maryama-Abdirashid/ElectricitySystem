import os

from flask import Flask, render_template
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import csrf, db, login_manager, migrate
from app.models import SystemSetting, User
from app.routes import ALL_BLUEPRINTS
from config import config_by_name


def create_app(config_name: str | None = None) -> Flask:
    """Application factory for the Electricity Billing Management System."""
    app = Flask(__name__, instance_relative_config=True)

    env_name = config_name or os.environ.get("FLASK_ENV", "development")
    cfg = config_by_name.get(env_name, config_by_name["development"])
    app.config.from_object(cfg)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    @login_manager.user_loader
    def load_user(user_id: str):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    for bp in ALL_BLUEPRINTS:
        app.register_blueprint(bp)

    @app.context_processor
    def inject_globals():
        try:
            currency = SystemSetting.get_value("currency_symbol", "$")
            company = SystemSetting.get_value("company_name", "VoltGrid Power Utility")
        except SQLAlchemyError:
            db.session.rollback()
            currency = "$"
            company = "VoltGrid Power Utility"
        return {
            "currency_symbol": currency,
            "company_name": company,
        }

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.errorhandler(403)
    def forbidden(_err):
        return render_template("errors/error.html", code=403, title="Access Denied", message="You do not have permission to access this resource."), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("errors/error.html", code=404, title="Page Not Found", message="The requested resource could not be found."), 404

    @app.errorhandler(500)
    def server_error(_err):
        db.session.rollback()
        return render_template("errors/error.html", code=500, title="Server Error", message="An unexpected error occurred. Please try again."), 500

    @app.cli.command("seed-db")
    def seed_db_command():
        """Seed roles, payment methods, system settings, and default tariffs."""
        from app.services.seed_service import seed_reference_data

        seed_reference_data()
        print("Reference data seeded successfully.")

    @app.cli.command("seed-sample")
    def seed_sample_command():
        """Seed sample users, customers, meters, readings, bills, and payments."""
        from app.services.seed_service import seed_sample_data

        seed_sample_data()
        print("Sample data seeded successfully.")

    return app
