"""Submit background work and retrieve its durable PostgreSQL record."""

from uuid import uuid4
from flask import Blueprint, current_app, jsonify, request
from app.extensions import db
from app.models import MonitoringJob, Service, TaskOutbox
from worker.tasks import publish_outbox_events

jobs_bp = Blueprint("jobs", __name__)


@jobs_bp.post("/jobs")
def create_job():
    payload = request.get_json(silent=True) or {}
    service_id = payload.get("service_id")

    if isinstance(service_id, bool) or not isinstance(service_id, int):
        return jsonify({
            "error": "validation_error",
            "message": "service_id must be an integer"
        }), 400

    service = db.session.get(Service, service_id)
    if (
        service is None
        or not service.enabled
        or service.is_archived
    ):
        return jsonify({
            "error": "service_not_found",
            "message": "Enabled, active service not found"
        }), 404

    job_id = str(uuid4())

    job = MonitoringJob(
        id=job_id,
        service_id=service.id,
        status="queued"
    )

    outbox_event = TaskOutbox(
        task_name="worker.perform_health_check",
        task_id=job_id,
        payload={
            "args": [job_id]
        },
        status="pending"
    )

    db.session.add(job)
    db.session.add(outbox_event)
    db.session.commit()

    try:
        publish_outbox_events.delay()
    except Exception:
        current_app.logger.warning(
            "Could not wake outbox publisher. "
            "The pending event will be retried by Celery Beat.",
            exc_info=True
        )

    return jsonify(job.to_dict()), 202


@jobs_bp.get("/jobs")
def list_jobs():
    """Return monitoring history with pagination."""

    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 10, type=int)

    # Validate pagination values.
    if page < 1 or per_page < 1:
        return jsonify({
            "error": "validation_error",
            "message": "page and per_page must be positive integers"
        }), 400

    # Prevent unnecessarily large responses.
    per_page = min(per_page, 100)

    pagination = (
        MonitoringJob.query
        .order_by(MonitoringJob.created_at.desc())
        .paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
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



@jobs_bp.get("/jobs/<job_id>")
def get_job(job_id):
    job = db.session.get(MonitoringJob, job_id)
    if job is None:
        return jsonify({"error": "job_not_found", "message": "Job not found"}), 404
    return jsonify(job.to_dict()), 200
