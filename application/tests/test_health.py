import os
from datetime import timedelta

import pytest

from app.extensions import db
from app.models import MonitoringJob, Service, utcnow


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


def test_scheduler_excludes_archived_services(app, monkeypatch):
    from worker.tasks import (
        perform_health_check,
        schedule_due_health_checks,
    )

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

        queued_task_ids = []

        def capture_task(*, args, task_id):
            queued_task_ids.append(task_id)

        monkeypatch.setattr(
            perform_health_check,
            "apply_async",
            capture_task
        )

        result = schedule_due_health_checks.run()

        jobs = MonitoringJob.query.all()
        assert result["due_services"] == 1
        assert result["queued_jobs"] == 1
        assert len(jobs) == 1
        assert jobs[0].service_id == active_service.id
        assert queued_task_ids == [jobs[0].id]
