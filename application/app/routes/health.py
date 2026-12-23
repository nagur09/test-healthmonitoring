"""Liveness and dependency readiness endpoints."""

from flask import Blueprint, current_app, jsonify
from redis import Redis
from sqlalchemy import text
from app.extensions import db

health_bp = Blueprint("health", __name__)


@health_bp.get("/")
def index():
    return jsonify({"name": "Service Health Monitoring API", "version": "1.0.0"})


@health_bp.get("/healthz")
def liveness():
    # Liveness checks only the process; it should not fail because Redis is down.
    return jsonify({"status": "alive"}), 200


@health_bp.get("/readyz")
def readiness():
    # Readiness checks dependencies required to accept monitoring jobs.
    try:
        db.session.execute(text("SELECT 1"))
        Redis.from_url(current_app.config["REDIS_URL"]).ping()
    except Exception:
        current_app.logger.exception("Readiness check failed")
        return jsonify({"status": "not_ready"}), 503
    return jsonify({"status": "ready", "dependencies": ["database", "redis"]}), 200


@health_bp.get("/api/status")
def status():
    return jsonify({"status": "ok", "component": "api"}), 200
