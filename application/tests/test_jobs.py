from app.extensions import db
from app.models import MonitoringJob, Service, TaskOutbox


def test_celery_uses_app_configured_broker(app):
    from app.celery_ext import celery

    assert celery.conf.broker_url == "memory://"
    assert celery.conf.result_backend == "cache+memory://"


def test_job_requires_integer_service_id(client):
    assert client.post("/api/jobs", json={"service_id": "no"}).status_code == 400


def test_job_unknown_service(client):
    assert client.post("/api/jobs", json={"service_id": 1234}).status_code == 404


def test_job_rejects_archived_service(client, app):
    with app.app_context():
        service = Service(
            name="Archived",
            url="https://archived.example.com",
            enabled=False,
            is_archived=True
        )
        db.session.add(service)
        db.session.commit()
        service_id = service.id

    response = client.post("/api/jobs", json={"service_id": service_id})

    assert response.status_code == 404
    assert response.json["error"] == "service_not_found"


def test_active_job_creates_outbox_event(client, app, monkeypatch):
    from worker.tasks import publish_outbox_events

    monkeypatch.setattr(publish_outbox_events, "delay", lambda: None)

    with app.app_context():
        service = Service(
            name="Active",
            url="https://active.example.com",
            enabled=True
        )
        db.session.add(service)
        db.session.commit()
        service_id = service.id

    response = client.post("/api/jobs", json={"service_id": service_id})

    assert response.status_code == 202

    with app.app_context():
        job = db.session.get(MonitoringJob, response.json["id"])
        event = TaskOutbox.query.filter_by(task_id=job.id).one()

        assert job.status == "queued"
        assert event.task_name == "worker.perform_health_check"
        assert event.status == "pending"
