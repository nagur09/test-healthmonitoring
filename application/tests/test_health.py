import os
from datetime import timedelta

import pytest

from app.extensions import db
from app.models import MonitoringJob, Service, TaskOutbox, utcnow


def test_basic_endpoints(client):
    assert client.get("/").status_code == 200
    assert client.get("/healthz").json["status"] == "alive"


@pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL") or not os.getenv("TEST_REDIS_URL"),
    reason="Set TEST_DATABASE_URL and TEST_REDIS_URL to run dependency integration checks",
)
def test_readiness_with_postgres_and_redis(client):
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json["status"] == "ready"


def test_metrics(client):
    response = client.get("/metrics")
    assert response.status_code == 200
    assert b"http_requests_total" in response.data


def test_worker_fails_queued_job_for_archived_service(app):
    from worker.tasks import perform_health_check

    with app.app_context():
        service = Service(
            name="Archived",
            url="https://archived.example.com",
            enabled=False,
            is_archived=True
        )
        db.session.add(service)
        db.session.commit()

        job = MonitoringJob(
            service_id=service.id,
            status="queued"
        )
        db.session.add(job)
        db.session.commit()
        job_id = job.id

        result = perform_health_check.run(job_id)

        persisted_job = db.session.get(MonitoringJob, job_id)
        assert result["status"] == "failed"
        assert persisted_job.status == "failed"
        assert persisted_job.error_message == (
            "Service was archived before health check execution"
        )


def test_scheduler_excludes_archived_services(app):
    from worker.tasks import schedule_due_health_checks

    with app.app_context():
        active_service = Service(
            name="Active",
            url="https://active.example.com",
            enabled=True,
            is_archived=False,
            next_check_at=utcnow() - timedelta(minutes=1)
        )
        archived_service = Service(
            name="Archived",
            url="https://archived.example.com",
            enabled=True,
            is_archived=True,
            next_check_at=utcnow() - timedelta(minutes=1)
        )
        db.session.add_all([active_service, archived_service])
        db.session.commit()

        result = schedule_due_health_checks.run()

        jobs = MonitoringJob.query.all()
        events = TaskOutbox.query.all()

        assert result["scheduled_jobs"] == 1
        assert len(jobs) == 1
        assert jobs[0].service_id == active_service.id
        assert len(events) == 1
        assert events[0].task_name == "worker.perform_health_check"
        assert events[0].task_id == jobs[0].id
        assert events[0].payload == {"args": [jobs[0].id]}


def test_duplicate_health_check_delivery_is_ignored(app, monkeypatch):
    from worker.tasks import perform_health_check

    with app.app_context():
        service = Service(
            name="Completed",
            url="https://completed.example.com",
            enabled=True
        )
        db.session.add(service)
        db.session.commit()

        job = MonitoringJob(
            service_id=service.id,
            status="succeeded"
        )
        db.session.add(job)
        db.session.commit()
        job_id = job.id

        def unexpected_request(*args, **kwargs):
            pytest.fail("Duplicate task delivery made an HTTP request")

        monkeypatch.setattr("worker.tasks.requests.get", unexpected_request)

        result = perform_health_check.run(job_id)

        assert result["status"] == "already_claimed"
        assert result["current_status"] == "succeeded"


def test_publisher_marks_outbox_event_published(app, monkeypatch):
    from app.celery_ext import celery
    from worker.tasks import publish_outbox_events

    with app.app_context():
        event = TaskOutbox(
            task_name="worker.perform_health_check",
            task_id="test-task-id",
            payload={"args": ["test-job-id"]},
            status="pending"
        )
        db.session.add(event)
        db.session.commit()
        event_id = event.id
        db.session.remove()

        sent_tasks = []

        def capture_send_task(task_name, *, args, kwargs, task_id):
            sent_tasks.append({
                "task_name": task_name,
                "args": args,
                "kwargs": kwargs,
                "task_id": task_id
            })

        monkeypatch.setattr(celery, "send_task", capture_send_task)

        result = publish_outbox_events.run()

        persisted_event = db.session.get(TaskOutbox, event_id)

        assert result["published_events"] == 1
        assert persisted_event.status == "published"
        assert persisted_event.published_at is not None
        assert sent_tasks == [{
            "task_name": "worker.perform_health_check",
            "args": ["test-job-id"],
            "kwargs": {},
            "task_id": "test-task-id"
        }]
