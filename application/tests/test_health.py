import os

import pytest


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
