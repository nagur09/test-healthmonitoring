from app.extensions import db
from app.models import Service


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
