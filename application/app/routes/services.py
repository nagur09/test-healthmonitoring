"""Service registration and listing endpoints."""

from flask import Blueprint, jsonify, request
from datetime import timedelta
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models import Service
from app.security import UnsafeTarget, validate_public_http_url
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from app.models import Service, MonitoringJob, utcnow

services_bp = Blueprint("services", __name__)


@services_bp.get("/services")
def list_services():
    items = Service.query.order_by(Service.id.asc()).all()
    return jsonify({"items": [item.to_dict() for item in items]}), 200


@services_bp.post("/services")
def create_service():
    payload = request.get_json(silent=True) or {}

    name = payload.get("name")
    url = payload.get("url")
    description = payload.get("description")
    interval = payload.get("check_interval_minutes", 5)

    if not isinstance(name, str) or not name.strip():
        return jsonify({
            "error": "validation_error",
            "message": "name is required"
        }), 400

    if not isinstance(url, str):
        return jsonify({
            "error": "validation_error",
            "message": "url is required"
        }), 400

    if type(interval) is not int or interval not in (1, 5, 10):
        return jsonify({
            "error": "validation_error",
            "message": "check_interval_minutes must be 1, 5 or 10"
        }), 400

    try:
        safe_url = validate_public_http_url(url)
    except UnsafeTarget as exc:
        return jsonify({
            "error": "unsafe_url",
            "message": str(exc)
        }), 400

    service = Service(
        name=name.strip(),
        url=safe_url,
        description=(
            description.strip()
            if isinstance(description, str)
            else None
        ),
        check_interval_minutes=interval,
        next_check_at=utcnow(),
    )

    db.session.add(service)

    try:
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        return jsonify({
            "error": "duplicate_url",
            "message": "URL already registered"
        }), 409

    return jsonify(service.to_dict()), 201

@services_bp.patch("/services/<int:service_id>")
def update_service(service_id):
    """Update service monitoring settings."""

    service = db.session.get(Service, service_id)

    if service is None:
        return jsonify({
            "error": "service_not_found",
            "message": "Service not found"
        }), 404

    payload = request.get_json(silent=True) or {}

    has_enabled = "enabled" in payload
    has_interval = "check_interval_minutes" in payload

    if not has_enabled and not has_interval:
        return jsonify({
            "error": "validation_error",
            "message": "Provide enabled or check_interval_minutes"
        }), 400

    enabled = payload.get("enabled")
    interval = payload.get("check_interval_minutes")

    if has_enabled and not isinstance(enabled, bool):
        return jsonify({
            "error": "validation_error",
            "message": "enabled must be true or false"
        }), 400

    if has_interval:
        if type(interval) is not int or interval not in (1, 5, 10):
            return jsonify({
                "error": "validation_error",
                "message": "check_interval_minutes must be 1, 5 or 10"
            }), 400

    if has_enabled:
        service.enabled = enabled

        if enabled:
            # Schedule the first check after enabling.
            service.next_check_at = utcnow()

    if has_interval:
        service.check_interval_minutes = interval

        if service.enabled:
            service.next_check_at = (
                utcnow() + timedelta(minutes=interval)
            )

    db.session.commit()

    return jsonify({
        "message": "Service monitoring settings updated",
        "service": service.to_dict()
    }), 200


@services_bp.get("/services/<int:service_id>")
def get_service_details(service_id):
    """Return one service and its monitoring statistics."""

    service = db.session.get(Service, service_id)

    if service is None:
        return jsonify({
            "error": "service_not_found",
            "message": "Service not found"
        }), 404

    jobs = MonitoringJob.query.filter_by(service_id=service_id)

    total = jobs.count()
    succeeded = jobs.filter_by(status="succeeded").count()
    failed = jobs.filter_by(status="failed").count()
    queued = jobs.filter_by(status="queued").count()
    running = jobs.filter_by(status="running").count()

    average_response = (
        db.session.query(func.avg(MonitoringJob.response_time_ms))
        .filter(
            MonitoringJob.service_id == service_id,
            MonitoringJob.response_time_ms.isnot(None)
        )
        .scalar()
    )

    success_rate = round((succeeded / total) * 100, 2) if total else 0

    return jsonify({
        "service": service.to_dict(),
        "statistics": {
            "total_checks": total,
            "succeeded": succeeded,
            "failed": failed,
            "queued": queued,
            "running": running,
            "success_rate": success_rate,
            "average_response_time_ms": (
                round(float(average_response), 2)
                if average_response is not None else None
            )
        }
    }), 200


@services_bp.get("/services/<int:service_id>/jobs")
def get_service_jobs(service_id):
    """Return paginated monitoring history for one service."""

    service = db.session.get(Service, service_id)

    if service is None:
        return jsonify({
            "error": "service_not_found",
            "message": "Service not found"
        }), 404

    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 10, type=int)

    if page < 1 or per_page < 1:
        return jsonify({
            "error": "validation_error",
            "message": "page and per_page must be positive integers"
        }), 400

    per_page = min(per_page, 100)

    pagination = (
        MonitoringJob.query
        .filter_by(service_id=service_id)
        .order_by(MonitoringJob.created_at.desc())
        .paginate(page=page, per_page=per_page, error_out=False)
    )

    return jsonify({
        "items": [job.to_dict() for job in pagination.items],
        "pagination": {
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "pages": pagination.pages,
            "has_next": pagination.has_next,
            "has_previous": pagination.has_prev
        }
    }), 200