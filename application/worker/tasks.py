
"""Celery tasks for scheduling and performing health checks."""

import time
from datetime import datetime, timezone, timedelta
from uuid import uuid4

import requests

from app.celery_ext import celery
from app.extensions import db
from app.models import MonitoringJob, Service
from app.security import UnsafeTarget, validate_public_http_url


@celery.task(bind=True, name="worker.perform_health_check", max_retries=0)
def perform_health_check(self, job_id):
    """Execute one health check and persist its result."""

    job = db.session.get(MonitoringJob, job_id)

    if job is None:
        return {"status": "missing", "job_id": job_id}

    # Do not execute a queued job for an archived service.
    if job.service is None or job.service.is_archived:
        job.status = "failed"
        job.error_message = "Service was archived before health check execution"
        job.finished_at = datetime.now(timezone.utc)
        db.session.commit()

        return {
            "job_id": job.id,
            "status": job.status,
            "message": job.error_message,
        }

    job.status = "running"
    job.started_at = datetime.now(timezone.utc)
    db.session.commit()

    started = time.perf_counter()

    try:
        # Revalidate when executing, not only when registering the service.
        target = validate_public_http_url(job.service.url)

        response = requests.get(
            target,
            timeout=5,
            allow_redirects=False,
            headers={"User-Agent": "ServiceHealthMonitor/1.0"},
        )

        job.http_status = response.status_code

        job.response_time_ms = round(
            (time.perf_counter() - started) * 1000, 2
        )

        job.status = (
            "succeeded"
            if 200 <= response.status_code < 400
            else "failed"
        )

        if job.status == "failed":
            job.error_message = (
                f"Target returned HTTP {response.status_code}"
            )

    except (requests.RequestException, UnsafeTarget) as exc:
        job.response_time_ms = round(
            (time.perf_counter() - started) * 1000, 2
        )

        job.status = "failed"
        job.error_message = str(exc)[:1000]

    finally:
        job.finished_at = datetime.now(timezone.utc)
        db.session.commit()

    return {
        "job_id": job.id,
        "status": job.status,
        "http_status": job.http_status,
    }


@celery.task(name="worker.schedule_due_health_checks")
def schedule_due_health_checks():
    """
    Find enabled services that are due for monitoring.

    Create a PostgreSQL job record and queue the existing
    perform_health_check task for each due service.
    """

    now = datetime.now(timezone.utc)

    due_services = (
        Service.query
        .filter(
            Service.enabled.is_(True),
            Service.is_archived.is_(False),
            db.or_(
                Service.next_check_at.is_(None),
                Service.next_check_at <= now,
            ),
        )
        .all()
    )

    scheduled_jobs = []

    for service in due_services:
        job = MonitoringJob(
            id=str(uuid4()),
            service_id=service.id,
            status="queued",
        )

        # Schedule this service's next monitoring time.
        service.next_check_at = now + timedelta(
            minutes=service.check_interval_minutes
        )

        db.session.add(job)
        scheduled_jobs.append(job)

    # Save jobs and next-check timestamps before publishing tasks.
    db.session.commit()

    queued_count = 0

    for job in scheduled_jobs:
        try:
            # Reuse the existing manual health-check task.
            perform_health_check.apply_async(
                args=[job.id],
                task_id=job.id,
            )

            queued_count += 1

        except Exception:
            job.status = "failed"
            job.error_message = (
                "Could not enqueue automatic check; "
                "verify Redis connectivity"
            )
            job.finished_at = datetime.now(timezone.utc)
            db.session.commit()

    return {
        "due_services": len(due_services),
        "queued_jobs": queued_count,
    }
