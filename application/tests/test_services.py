from app.extensions import db
from app.models import MonitoringJob, Service


def test_create_and_list_service(client, monkeypatch):
    from app.routes import services
    monkeypatch.setattr(services, "validate_public_http_url", lambda value: value)
    response = client.post("/api/services", json={
        "name": "Example", "url": "https://example.com", "description": "test",
    })
    assert response.status_code == 201
    assert client.get("/api/services").json["items"][0]["name"] == "Example"


def test_service_requires_name(client):
    assert client.post("/api/services", json={"url": "https://example.com"}).status_code == 400


def test_edit_and_archive_service(client, app, monkeypatch):
    from app.routes import services

    monkeypatch.setattr(
        services,
        "validate_public_http_url",
        lambda value: value
    )

    create_response = client.post("/api/services", json={
        "name": "Example",
        "url": "https://example.com",
    })
    service_id = create_response.json["id"]

    edit_response = client.put(
        f"/api/services/{service_id}",
        json={
            "name": "Updated Example",
            "url": "https://updated.example.com",
            "description": "Updated",
            "check_interval_minutes": 10,
        }
    )

    assert edit_response.status_code == 200
    assert edit_response.json["service"]["name"] == "Updated Example"
    assert edit_response.json["service"]["check_interval_minutes"] == 10

    with app.app_context():
        db.session.add(MonitoringJob(
            service_id=service_id,
            status="succeeded"
        ))
        db.session.commit()

    archive_response = client.delete(f"/api/services/{service_id}")

    assert archive_response.status_code == 200
    assert archive_response.json["service"]["is_archived"] is True
    assert archive_response.json["service"]["enabled"] is False

    active_services = client.get("/api/services").json["items"]
    assert all(item["id"] != service_id for item in active_services)

    history_response = client.get(
        f"/api/services/{service_id}/jobs"
    )
    assert history_response.status_code == 200
    assert history_response.json["pagination"]["total"] == 1

    assert client.patch(
        f"/api/services/{service_id}",
        json={"enabled": True}
    ).status_code == 409

    assert client.put(
        f"/api/services/{service_id}",
        json={"name": "No longer editable"}
    ).status_code == 409

    archived_response = client.get("/api/services/archived")
    assert archived_response.status_code == 200
    assert archived_response.json["total"] == 1
    assert archived_response.json["items"][0]["id"] == service_id

    restore_response = client.post(
        f"/api/services/{service_id}/restore"
    )
    assert restore_response.status_code == 200
    assert restore_response.json["service"]["is_archived"] is False
    assert restore_response.json["service"]["enabled"] is True

    assert client.get("/api/services/archived").json["total"] == 0
    assert client.get("/api/services").json["items"][0]["id"] == service_id
