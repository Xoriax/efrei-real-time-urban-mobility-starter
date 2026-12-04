"""Cas d'erreur des clients API et programme de démonstration du starter."""
import pytest
import requests

from starter import main as demo
from starter.api import dott_api, weather_api


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


def answer(monkeypatch, module, outcome):
    def get(*args, **kwargs):
        if isinstance(outcome, requests.RequestException):
            raise outcome
        return FakeResponse(outcome)

    monkeypatch.setattr(module.requests, "get", get)


@pytest.mark.parametrize("outcome", [requests.ConnectionError(), ValueError(), ["a list"]])
def test_dott_invalid_responses(monkeypatch, outcome):
    answer(monkeypatch, dott_api, outcome)
    with pytest.raises(dott_api.GBFSError):
        dott_api.discover_feeds()


@pytest.mark.parametrize("outcome", [requests.Timeout(), ValueError()])
def test_weather_invalid_responses(monkeypatch, outcome):
    answer(monkeypatch, weather_api, outcome)
    with pytest.raises(weather_api.WeatherAPIError):
        weather_api.get_current_weather()


def test_unknown_feed(monkeypatch):
    monkeypatch.setattr(dott_api, "discover_feeds", lambda: {})
    with pytest.raises(dott_api.GBFSError):
        dott_api.get_feed("free_bike_status")


@pytest.mark.parametrize("function, key", [
    (dott_api.get_vehicles, "bikes"),
    (dott_api.get_station_information, "stations"),
    (dott_api.get_station_status, "stations"),
])
def test_feed_lists_are_validated(monkeypatch, function, key):
    monkeypatch.setattr(dott_api, "get_feed", lambda name: {"data": {key: [{"id": 1}]}})
    assert function() == [{"id": 1}]
    monkeypatch.setattr(dott_api, "get_feed", lambda name: {"data": {key: "invalid"}})
    with pytest.raises(dott_api.GBFSError):
        function()


def fail(error):
    def call():
        raise error
    return call


@pytest.mark.parametrize("vehicles", [[{"bike_id": "b1"}], []])
def test_demo_success(monkeypatch, capsys, vehicles):
    monkeypatch.setattr(demo, "get_vehicles", lambda: vehicles)
    monkeypatch.setattr(demo, "get_current_weather", lambda: {"current": {"time": "now"}})
    assert demo.main() == 0
    assert "[OK]" in capsys.readouterr().out


def test_demo_reports_source_failures(monkeypatch):
    monkeypatch.setattr(demo, "get_vehicles", fail(dott_api.GBFSError("down")))
    assert demo.main() == 1
    monkeypatch.setattr(demo, "get_vehicles", lambda: [])
    monkeypatch.setattr(demo, "get_current_weather", fail(weather_api.WeatherAPIError("down")))
    assert demo.main() == 1
