"""Health endpoint behaviour, including the no-database case."""


def test_root_returns_identity(client):
    body = client.get("/").json()
    assert body["name"] == "SwingPilot AI"
    assert body["api"] == "/api/v1"


def test_liveness_is_independent_of_database(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app"] == "SwingPilot AI"
    assert body["uptime_seconds"] >= 0


def test_database_health_reports_not_configured_honestly(client):
    response = client.get("/api/v1/health/database")
    assert response.status_code == 200
    body = response.json()
    # No DATABASE_URL in the test environment: the API must say so rather than
    # claim a healthy connection.
    assert body["status"] == "not_configured"
    assert body["server_version"] is None
    assert body["url"] is None
    assert "DATABASE_URL" in body["detail"]


def test_system_health_is_degraded_without_database(client):
    body = client.get("/api/v1/health/system").json()
    assert body["status"] == "degraded"
    assert body["service"]["status"] == "ok"
    assert body["database"]["status"] == "not_configured"


def test_openapi_schema_is_served(client):
    assert client.get("/openapi.json").status_code == 200
