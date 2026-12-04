from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
VEHICLE = {"bike_id": "b1", "battery_percent": 15.0}
RUN = {"started_at": NOW, "status": "success", "vehicles": 1, "rejected": {}, "errors": []}


class FakeRepository:
    def __init__(self):
        self.calls = []
        self.empty = False
        self.error = None

    def _answer(self, name, value, *args):
        if self.error:
            raise self.error
        self.calls.append((name, args))
        return None if self.empty else value

    def ping(self):
        self._answer("ping", None)

    def vehicles(self, filters, limit, offset):
        self._answer("vehicles", None, filters, limit, offset)
        return [VEHICLE], 41

    def vehicle(self, bike_id):
        return self._answer("vehicle", VEHICLE, bike_id)

    def vehicle_types(self):
        return self._answer("types", ["dott_bicycle"])

    def latest_kpis(self):
        return self._answer("kpis", {"total": 1, "snapshot_ts": NOW})

    def history(self, start, end, limit):
        self._answer("history", None, start, end, limit)
        return []

    def latest_weather(self):
        return self._answer("weather", {"temperature_c": 5.0})

    def latest_run(self):
        return self._answer("run", RUN)

    def latest_success_time(self):
        return self._answer("success_time", NOW)


@pytest.fixture
def repository():
    return FakeRepository()


@pytest.fixture
def client(repository):
    return TestClient(create_app(repository), raise_server_exceptions=False)


def test_health_ok_and_liveness(client):
    assert client.get("/api/health").json()["data"] == {"database": "up"}
    assert client.get("/api/health/live").status_code == 200


def test_health_reports_database_down_but_stays_alive(client, repository):
    repository.error = ConnectionError("host=secret")
    response = client.get("/api/health")
    assert response.status_code == 503
    assert "secret" not in response.text
    assert client.get("/api/health/live").status_code == 200


def test_vehicles_envelope_pagination_and_filters(client, repository):
    response = client.get("/api/vehicles", params={
        "battery_below": 20, "min_range_km": 1, "available": "true",
        "vehicle_type": "dott_bicycle", "limit": 10, "offset": 20,
    })
    assert response.json() == {
        "success": True, "data": [VEHICLE], "error": None,
        "meta": {"total": 41, "limit": 10, "offset": 20},
    }
    filters, limit, offset = repository.calls[-1][1]
    assert filters.battery_below == 20
    assert filters.available is True
    assert filters.max_range_km is None
    assert (limit, offset) == (10, 20)


@pytest.mark.parametrize("params", [
    {"battery_below": 101}, {"battery_min": -1}, {"min_range_km": -1},
    {"limit": 0}, {"limit": 20000}, {"offset": -1}, {"available": "maybe"},
    {"vehicle_type": "x'; DROP"}, {"battery_min": 50, "battery_below": 20},
    {"min_range_km": 9, "max_range_km": 1},
])
def test_vehicles_rejects_invalid_parameters(client, repository, params):
    response = client.get("/api/vehicles", params=params)
    assert response.status_code == 422
    assert response.json()["success"] is False
    assert repository.calls == []


@pytest.mark.parametrize("path", [
    "/api/vehicles/b1", "/api/vehicle-types", "/api/kpis",
    "/api/weather", "/api/ingestion/latest",
])
def test_read_endpoints(client, path):
    body = client.get(path).json()
    assert body["success"] is True
    assert body["data"]


@pytest.mark.parametrize("path", [
    "/api/vehicles/unknown", "/api/kpis", "/api/weather", "/api/ingestion/latest",
])
def test_missing_data_returns_404(client, repository, path):
    repository.empty = True
    response = client.get(path)
    assert response.status_code == 404
    assert response.json()["success"] is False


def test_history_defaults_to_last_24_hours(client, repository):
    assert client.get("/api/history").json()["data"] == []
    start, end, _ = repository.calls[-1][1]
    assert (end - start).total_seconds() == 86400


@pytest.mark.parametrize("params", [
    {"from": "2026-12-05T00:00:00Z", "to": "2026-12-04T00:00:00Z"},
    {"from": "2026-10-01T00:00:00Z", "to": "2026-12-04T00:00:00Z"},
    {"from": "not-a-date"},
])
def test_history_rejects_invalid_period(client, params):
    assert client.get("/api/history", params=params).status_code == 422


def test_history_accepts_dates_without_timezone_as_utc(client, repository):
    client.get("/api/history", params={"from": "2026-12-04T00:00:00", "to": "2026-12-04T12:00:00Z"})
    start, end, _ = repository.calls[-1][1]
    assert start.tzinfo is not None and end == NOW


@pytest.mark.parametrize("error, status", [
    (__import__("psycopg").OperationalError("password=secret"), 503),
    (RuntimeError("secret"), 500),
])
def test_errors_do_not_leak_details(client, repository, error, status):
    repository.error = error
    response = client.get("/api/kpis")
    assert response.status_code == status
    assert "secret" not in response.text
    assert response.json()["success"] is False


def test_unknown_route_uses_envelope(client):
    assert client.get("/nope").json()["success"] is False


def test_rate_limit_spares_health(repository):
    client = TestClient(create_app(repository, rate_limit=2))
    statuses = [client.get("/api/kpis").status_code for _ in range(3)]
    assert statuses == [200, 200, 429]
    assert client.get("/api/health").status_code == 200


def test_metrics_expose_requests_and_ingestion(client):
    client.get("/api/vehicles/b1")
    text = client.get("/metrics").text
    assert 'route="/api/vehicles/{bike_id}"' in text
    assert "mobility_last_successful_ingestion_timestamp_seconds" in text
    assert "mobility_database_up 1.0" in text


def test_metrics_still_served_when_database_is_down(client, repository):
    repository.error = ConnectionError()
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "mobility_database_up 0.0" in response.text


def test_openapi_documents_endpoints(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/api/health", "/api/vehicles", "/api/history"} <= set(paths)


def test_factory_builds_app_from_environment(monkeypatch):
    from backend import main

    monkeypatch.setenv("POSTGRES_PASSWORD", "test-only")
    monkeypatch.setattr(main, "load_dotenv", lambda: None)
    assert main.create().title == "Real-Time Urban Mobility Intelligence"
