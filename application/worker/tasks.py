
"""Celery tasks for scheduling and performing health checks."""

import time
from datetime import datetime, timezone, timedelta
from uuid import uuid4

import requests
from sqlalchemy import and_, or_

from app.celery_ext import celery
from app.extensions import db
from app.models import MonitoringJob, Service, TaskOutbox
from app.security import UnsafeTarget, validate_public_http_url


@celery.task(bind=True, name="worker.perform_health_check", max_retries=0)
def perform_health_check(self, job_id):
    """Execute one health check and persist its result."""

    job = db.session.get(MonitoringJob, job_id)

    if job is None:
        return {"status": "missing", "job_id": job_id}

    if job.status != "queued":
        return {
            "status": "already_claimed",
            "job_id": job_id,
            "current_status": job.status
        }

    # Do not execute a queued job for an archived service.
    if job.service is None or job.service.is_archived:
        updated = (
            MonitoringJob.query
            .filter_by(id=job_id, status="queued")
            .update(
                {
                    "status": "failed",
                    "error_message": (
                        "Service was archived before health check execution"
                    ),
                    "finished_at": datetime.now(timezone.utc),
                },
                synchronize_session=False
            )
        )

        db.session.commit()

        return {
            "job_id": job_id,
            "status": "failed" if updated else "already_claimed"
        }

    # Atomically claim the job. Only one worker can change queued -> running.
    claimed = (
        MonitoringJob.query
        .filter_by(id=job_id, status="queued")
        .update(
            {
                "status": "running",
                "started_at": datetime.now(timezone.utc),
            },
            synchronize_session=False
        )
    )

    db.session.commit()

    if claimed != 1:
        return {
            "status": "already_claimed",
            "job_id": job_id
        }

    # Reload because the bulk update bypassed ORM synchronization.
    db.session.expire_all()
    job = db.session.get(MonitoringJob, job_id)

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
    Atomically claim due services and create monitoring jobs.

    PostgreSQL row locks prevent overlapping scheduler executions
    from scheduling the same service.
    """

    now = datetime.now(timezone.utc)

    scheduled_count = 0
    batch_size = 100

    with db.session.begin():
        due_services = (
            Service.query
            .filter(
                Service.enabled.is_(True),
                Service.is_archived.is_(False),
                or_(
                    Service.next_check_at.is_(None),
                    Service.next_check_at <= now
                )
            )
            .order_by(
                Service.next_check_at.asc().nullsfirst(),
                Service.id.asc()
            )
            .with_for_update(skip_locked=True)
            .limit(batch_size)
            .all()
        )

        for service in due_services:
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

            service.next_check_at = (
                now + timedelta(
                    minutes=service.check_interval_minutes
                )
            )

            db.session.add(job)
            db.session.add(outbox_event)
            scheduled_count += 1

    return {
        "scheduled_jobs": scheduled_count,
        "message": "Due services processed successfully"
    }


@celery.task(name="worker.publish_outbox_events")
def publish_outbox_events():
    """
    Publish pending outbox events to Redis.

    Events are claimed using PostgreSQL row locks and a lease.
    Failed publishing attempts return to pending for retry.
    """

    now = datetime.now(timezone.utc)
    lease_duration = timedelta(minutes=2)
    batch_size = 100
    claimed_events = []

    with db.session.begin():
        events = (
            TaskOutbox.query
            .filter(
                or_(
                    TaskOutbox.status == "pending",
                    and_(
                        TaskOutbox.status == "processing",
                        or_(
                            TaskOutbox.locked_until.is_(None),
                            TaskOutbox.locked_until <= now
                        )
                    )
                )
            )
            .order_by(TaskOutbox.created_at.asc())
            .with_for_update(skip_locked=True)
            .limit(batch_size)
            .all()
        )

        for event in events:
            event.status = "processing"
            event.locked_until = now + lease_duration
            event.attempts += 1

            claimed_events.append({
                "id": event.id,
                "task_name": event.task_name,
                "task_id": event.task_id,
                "payload": event.payload
            })

    published_count = 0
    failed_count = 0

    for event_data in claimed_events:
        event_id = event_data["id"]

        try:
            payload = event_data["payload"]

            celery.send_task(
                event_data["task_name"],
                args=payload.get("args", []),
                kwargs=payload.get("kwargs", {}),
                task_id=event_data["task_id"]
            )

            with db.session.begin():
                event = db.session.get(TaskOutbox, event_id)

                if event and event.status == "processing":
                    event.status = "published"
                    event.published_at = datetime.now(timezone.utc)
                    event.locked_until = None
                    event.last_error = None

            published_count += 1

        except Exception as exc:
            db.session.rollback()

            try:
                with db.session.begin():
                    event = db.session.get(TaskOutbox, event_id)

                    if event and event.status == "processing":
                        event.status = "pending"
                        event.locked_until = None
                        event.last_error = str(exc)[:1000]

            except Exception:
                db.session.rollback()
                raise

            failed_count += 1

    return {
        "claimed_events": len(claimed_events),
        "published_events": published_count,
        "failed_events": failed_count
    }
