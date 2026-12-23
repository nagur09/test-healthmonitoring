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
