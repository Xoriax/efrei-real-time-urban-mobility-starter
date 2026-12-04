from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from frontend.api_client import ApiClient, ApiError

APP = str(Path(__file__).resolve().parents[1] / "frontend" / "app.py")


@pytest.fixture
def api(monkeypatch):
    calls = []
    vehicle = {"bike_id": "b1", "vehicle_type_id": "dott_bicycle", "lat": 48.85, "lon": 2.35,
               "battery_percent": 10.0, "battery_level": "critical", "range_km": 4.0,
               "is_disabled": False, "is_reserved": False, "is_available": True,
               "last_reported": None}

    def vehicles(self, params):
        calls.append(params)
        return [vehicle]

    monkeypatch.setattr(ApiClient, "vehicles", vehicles)
    monkeypatch.setattr(ApiClient, "vehicle_types", lambda self: ["dott_bicycle"])
    monkeypatch.setattr(ApiClient, "history", lambda self, hours: [])
    monkeypatch.setattr(ApiClient, "latest_run", lambda self: {
        "started_at": "2026-12-04T10:00:00+00:00", "status": "partial"})
    monkeypatch.setattr(ApiClient, "weather", lambda self: None)
    st.cache_data.clear()
    return calls


def run():
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    return app


def test_shows_kpis_and_last_ingestion(api):
    app = run()
    assert [metric.label for metric in app.metric][:2] == ["Véhicules", "Disponibles"]
    assert len(app.metric) == 7
    assert any("04/12/2026 11:00" in item.value for item in app.caption)
    assert app.warning
    assert api[-1] == {}


def test_critical_battery_shortcut(api):
    app = run()
    app.button(key="critical").click().run()
    assert api[-1] == {"battery_below": 20}
    app.button(key="reset").click().run()
    assert app.slider(key="battery_below").value == 100


def test_refresh_button_refetches(api):
    app = run()
    before = len(api)
    app.button(key="refresh").click().run()
    assert len(api) > before


def test_api_down_shows_a_message(api, monkeypatch):
    def fail(self):
        raise ApiError("API injoignable.")

    monkeypatch.setattr(ApiClient, "vehicle_types", fail)
    app = run()
    assert "API injoignable." in app.error[0].value


def test_no_matching_vehicle(api, monkeypatch):
    monkeypatch.setattr(ApiClient, "vehicles", lambda self, params: [])
    app = run()
    assert app.info
