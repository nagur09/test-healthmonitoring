
"""Flask application factory."""

from flask import Flask, jsonify, render_template

from app.celery_ext import init_celery
from app.config import Config
from app.extensions import db, migrate
from app.metrics import register_metrics
from app.routes.health import health_bp
from app.routes.services import services_bp
from app.routes.dashboard import dashboard_bp


def create_app(test_config=None):
    """Create the API and initialize shared extensions."""

    # Create Flask application
    app = Flask(__name__)

    # Load application configuration
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    # Validate database configuration
    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        raise RuntimeError(
            "DATABASE_URL must be set to a PostgreSQL connection string"
        )

    # Initialize database and migrations
    db.init_app(app)
    migrate.init_app(app, db)

    # Initialize Celery
    init_celery(app)

    # Register database models with SQLAlchemy
    from app import models  # noqa: F401

    # Import job routes
    from app.routes.jobs import jobs_bp

    # Register application blueprints
    app.register_blueprint(health_bp)
    app.register_blueprint(services_bp, url_prefix="/api")
    app.register_blueprint(jobs_bp, url_prefix="/api")
    app.register_blueprint(dashboard_bp)

    # Register Prometheus metrics
    register_metrics(app)

    # Service Details page
    @app.get("/services/<int:service_id>")
    def service_details_page(service_id):
        """Render the details page for an existing service."""

        from app.models import Service

        service = db.session.get(Service, service_id)

        if service is None:
            return jsonify({
                "error": "service_not_found",
                "message": "Service not found"
            }), 404

        return render_template(
            "service_details.html",
            service_id=service_id
        )

    # Handle unknown routes
    @app.errorhandler(404)
    def not_found(_error):
        return jsonify({
            "error": "not_found",
            "message": "Resource not found"
        }), 404

    return app
