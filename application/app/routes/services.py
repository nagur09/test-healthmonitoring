"""Service registration and listing endpoints."""

from datetime import timedelta

from flask import Blueprint, jsonify, request
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Service, MonitoringJob, utcnow
from app.security import UnsafeTarget, validate_public_http_url


services_bp = Blueprint("services", __name__)


@services_bp.get("/services")
def list_services():
    """Return active services only."""

    items = (
        Service.query
        .filter(Service.is_archived.is_(False))
        .order_by(Service.id.asc())
        .all()
    )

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

    if service.is_archived:
        return jsonify({
            "error": "service_archived",
            "message": "Archived services cannot be updated"
        }), 409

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

    if has_interval:
        service.check_interval_minutes = interval

    if not service.enabled:
        service.next_check_at = None
    elif has_enabled and enabled:
        service.next_check_at = utcnow()
    elif has_interval:
        service.next_check_at = (
            utcnow() + timedelta(minutes=interval)
        )

    db.session.commit()

    return jsonify({
        "message": "Service monitoring settings updated",
        "service": service.to_dict()
    }), 200


@services_bp.put("/services/<int:service_id>")
def edit_service(service_id):
    """Edit an existing service's details."""

    service = db.session.get(Service, service_id)

    if service is None:
        return jsonify({
            "error": "service_not_found",
            "message": "Service not found"
        }), 404

    if service.is_archived:
        return jsonify({
            "error": "service_archived",
            "message": "Archived services cannot be edited"
        }), 409

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify({
            "error": "validation_error",
            "message": "A valid JSON object is required"
        }), 400

    allowed_fields = {
        "name",
        "url",
        "description",
        "check_interval_minutes"
    }

    if not payload or not set(payload).issubset(allowed_fields):
        return jsonify({
            "error": "validation_error",
            "message": "Provide valid service fields to update"
        }), 400

    # Validate and update service name.
    if "name" in payload:
        name = payload["name"]

        if not isinstance(name, str) or not name.strip():
            return jsonify({
                "error": "validation_error",
                "message": "Service name is required"
            }), 400

        if len(name.strip()) > 120:
            return jsonify({
                "error": "validation_error",
                "message": "Service name cannot exceed 120 characters"
            }), 400

        service.name = name.strip()

    # Validate and update URL.
    if "url" in payload:
        url = payload["url"]

        if not isinstance(url, str) or not url.strip():
            return jsonify({
                "error": "validation_error",
                "message": "A valid service URL is required"
            }), 400

        if len(url.strip()) > 2048:
            return jsonify({
                "error": "validation_error",
                "message": "URL cannot exceed 2048 characters"
            }), 400

        try:
            service.url = validate_public_http_url(url.strip())
        except UnsafeTarget as exc:
            return jsonify({
                "error": "unsafe_url",
                "message": str(exc)
            }), 400

    # Validate and update description.
    if "description" in payload:
        description = payload["description"]

        if description is not None and not isinstance(description, str):
            return jsonify({
                "error": "validation_error",
                "message": "Description must be text or null"
            }), 400

        if isinstance(description, str) and len(description) > 500:
            return jsonify({
                "error": "validation_error",
                "message": "Description cannot exceed 500 characters"
            }), 400

        service.description = (
            description.strip() if isinstance(description, str) else None
        )

    # Validate and update monitoring interval.
    if "check_interval_minutes" in payload:
        interval = payload["check_interval_minutes"]

        if type(interval) is not int or interval not in (1, 5, 10):
            return jsonify({
                "error": "validation_error",
                "message": "Monitoring interval must be 1, 5 or 10"
            }), 400

        service.check_interval_minutes = interval

        if service.enabled:
            service.next_check_at = (
                utcnow() + timedelta(minutes=interval)
            )

    try:
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        return jsonify({
            "error": "duplicate_url",
            "message": "This URL is already registered"
        }), 409

    return jsonify({
        "message": "Service updated successfully",
        "service": service.to_dict()
    }), 200


@services_bp.delete("/services/<int:service_id>")
def archive_service(service_id):
    """Archive a service without deleting its monitoring history."""

    service = db.session.get(Service, service_id)

    if service is None:
        return jsonify({
            "error": "service_not_found",
            "message": "Service not found"
        }), 404

    if service.is_archived:
        return jsonify({
            "error": "service_archived",
            "message": "Service is already archived"
        }), 409

    # Stop future automatic and manual monitoring.
    service.is_archived = True
    service.enabled = False
    service.next_check_at = None

    # Do not delete any MonitoringJob records.
    db.session.commit()

    return jsonify({
        "message": "Service archived successfully",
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



@services_bp.get("/services/<int:service_id>/analytics")
def get_service_analytics(service_id):
    """Return historical monitoring analytics for one service."""

    # Check whether the service exists.
    service = db.session.get(Service, service_id)

    if service is None:
        return jsonify({
            "error": "service_not_found",
            "message": "Service not found"
        }), 404

    # Supported analytics time ranges.
    ranges = {
        "1h": timedelta(hours=1),
        "24h": timedelta(hours=24),
        "7d": timedelta(days=7),
        "30d": timedelta(days=30),
    }

    selected_range = request.args.get("range", "24h")

    if selected_range not in ranges:
        return jsonify({
            "error": "validation_error",
            "message": "range must be one of: 1h, 24h, 7d, 30d"
        }), 400

    # Calculate the beginning of the selected time range.
    since = utcnow() - ranges[selected_range]

    # Get all jobs for this service within the selected range.
    base_query = MonitoringJob.query.filter(
        MonitoringJob.service_id == service_id,
        MonitoringJob.created_at >= since
    )

    # Count jobs grouped by status.
    status_rows = (
        base_query
        .with_entities(
            MonitoringJob.status,
            func.count(MonitoringJob.id)
        )
        .group_by(MonitoringJob.status)
        .all()
    )

    status_counts = {
        status: count
        for status, count in status_rows
    }

    succeeded = status_counts.get("succeeded", 0)
    failed = status_counts.get("failed", 0)
    queued = status_counts.get("queued", 0)
    running = status_counts.get("running", 0)

    total = sum(status_counts.values())
    completed = succeeded + failed

    success_rate = (
        round((succeeded / completed) * 100, 2)
        if completed else 0
    )

    # Calculate average response time.
    average_response = (
        base_query
        .with_entities(
            func.avg(MonitoringJob.response_time_ms)
        )
        .scalar()
    )

    # Get HTTP status distribution.
    http_rows = (
        base_query
        .filter(MonitoringJob.http_status.isnot(None))
        .with_entities(
            MonitoringJob.http_status,
            func.count(MonitoringJob.id)
        )
        .group_by(MonitoringJob.http_status)
        .order_by(MonitoringJob.http_status)
        .all()
    )

    http_distribution = [
        {
            "http_status": status,
            "count": count
        }
        for status, count in http_rows
    ]

    # Get the latest 500 checks that have response-time data.
    # Reverse them so the chart displays oldest to newest.
    trend_jobs = (
        base_query
        .filter(MonitoringJob.response_time_ms.isnot(None))
        .order_by(MonitoringJob.created_at.desc())
        .limit(500)
        .all()
    )

    trend_jobs.reverse()

    response_time_history = [
        {
            "created_at": job.created_at.isoformat(),
            "response_time_ms": job.response_time_ms,
            "status": job.status
        }
        for job in trend_jobs
    ]

    return jsonify({
        "service_id": service.id,
        "service_name": service.name,
        "range": selected_range,
        "summary": {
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
        },
        "status_distribution": status_counts,
        "http_distribution": http_distribution,
        "response_time_history": response_time_history
    }), 200


@services_bp.post("/services/<int:service_id>/restore")
def restore_service(service_id):
    service = db.session.get(Service, service_id)

    if service is None:
        return jsonify({
            "error": "service_not_found",
            "message": "Service not found"
        }), 404

    if not service.is_archived:
        return jsonify({
            "message": "Service is already active"
        }), 200

    service.is_archived = False
    service.enabled = True
    service.next_check_at = utcnow()

    db.session.commit()

    return jsonify({
        "message": "Service restored successfully",
        "service": service.to_dict()
    }), 200

@services_bp.get("/services/archived")
def list_archived_services():
    services = (
        Service.query
        .filter(Service.is_archived.is_(True))
        .order_by(Service.id.asc())
        .all()
    )

    return jsonify({
        "items": [service.to_dict() for service in services],
        "total": len(services)
    }), 200