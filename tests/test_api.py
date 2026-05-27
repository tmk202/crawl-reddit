from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app


def override_settings(tmp_path: Path, environment: str = "production", api_key: str = "test-key"):
    def _override() -> Settings:
        return Settings(
            ENVIRONMENT=environment,
            API_KEY=api_key,
            DATABASE_PATH=tmp_path / "test.sqlite3",
            SCHEDULED_SCAN_ENABLED=False,
        )

    return _override


def test_health_is_public_in_production(tmp_path) -> None:
    app.dependency_overrides[get_settings] = override_settings(tmp_path)
    try:
        client = TestClient(app)
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["ok"] is True
    finally:
        app.dependency_overrides.clear()


def test_leads_requires_api_key_in_production(tmp_path) -> None:
    app.dependency_overrides[get_settings] = override_settings(tmp_path)
    try:
        client = TestClient(app)
        assert client.get("/leads").status_code == 401
        assert client.get("/leads", headers={"X-API-Key": "test-key"}).status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_update_lead_status(tmp_path) -> None:
    app.dependency_overrides[get_settings] = override_settings(tmp_path)
    try:
        client = TestClient(app)
        headers = {"X-API-Key": "test-key"}
        response = client.patch(
            "/leads/999",
            headers=headers,
            json={"status": "contacted", "notes": "No row"},
        )
        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()
