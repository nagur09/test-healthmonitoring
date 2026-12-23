def test_celery_uses_app_configured_broker(app):
    from app.celery_ext import celery

    assert celery.conf.broker_url == "memory://"
    assert celery.conf.result_backend == "cache+memory://"


def test_job_requires_integer_service_id(client):
    assert client.post("/api/jobs", json={"service_id": "no"}).status_code == 400


def test_job_unknown_service(client):
    assert client.post("/api/jobs", json={"service_id": 1234}).status_code == 404
