from datetime import datetime, timezone

import pytest

from data_pipeline import __main__ as cli
from data_pipeline import pipeline
from data_pipeline.extract import with_retry
from starter.api.dott_api import GBFSError
from starter.api.weather_api import WeatherAPIError

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
VEHICLE = {"bike_id": "b1", "lat": 48.85, "lon": 2.35, "current_fuel_percent": 0.1,
           "is_disabled": False, "is_reserved": False}


def fail_with(error):
    def call():
        raise error
    return call


def test_with_retry_recovers_with_exponential_backoff():
    outcomes = [GBFSError("a"), GBFSError("b"), "ok"]
    delays = []

    def call():
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    assert with_retry(call, GBFSError, sleep=delays.append) == "ok"
    assert delays == [1, 2]


def test_with_retry_gives_up_and_raises():
    delays = []
    with pytest.raises(GBFSError):
        with_retry(fail_with(GBFSError("down")), GBFSError, sleep=delays.append)
    assert delays == [1, 2]


def test_with_retry_rejects_zero_attempts():
    with pytest.raises(ValueError):
        with_retry(lambda: None, GBFSError, attempts=0)


def collect(**overrides):
    options = {
        "fetch_vehicles": lambda: [VEHICLE],
        "fetch_weather": lambda: {"current": {"temperature_2m": 5}},
        "now": lambda: NOW,
        "sleep": lambda _: None,
    }
    return pipeline.collect(**{**options, **overrides})


def test_collect_returns_vehicles_and_weather():
    snapshot = collect()
    assert len(snapshot.vehicles) == 1
    assert snapshot.weather["temperature_c"] == 5.0
    assert snapshot.errors == ()


def test_weather_outage_does_not_lose_vehicles():
    snapshot = collect(fetch_weather=fail_with(WeatherAPIError("down")))
    assert len(snapshot.vehicles) == 1
    assert snapshot.weather is None
    assert "down" in snapshot.errors[0]


def test_vehicle_outage_is_propagated():
    with pytest.raises(GBFSError):
        collect(fetch_vehicles=fail_with(GBFSError("down")))


def test_cli_success(monkeypatch, capsys):
    snapshot = collect()
    monkeypatch.setattr(cli, "collect", lambda: snapshot)
    assert cli.main() == 0
    assert '"critical": 1' in capsys.readouterr().out


def test_cli_failure(monkeypatch):
    monkeypatch.setattr(cli, "collect", fail_with(GBFSError("down")))
    assert cli.main() == 1
