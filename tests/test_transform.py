from datetime import datetime, timezone

import pandas as pd
import pytest

from data_pipeline import rules
from data_pipeline.transform import transform_vehicles, transform_weather

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


def vehicle(**overrides):
    base = {
        "bike_id": "b1",
        "vehicle_type_id": "dott_bicycle",
        "lat": 48.8566,
        "lon": 2.3522,
        "current_fuel_percent": 0.5,
        "current_range_meters": 14500,
        "is_disabled": False,
        "is_reserved": False,
        "last_reported": int(NOW.timestamp()) - 60,
    }
    return {**base, **overrides}


def single(**overrides):
    return transform_vehicles([vehicle(**overrides)], NOW).vehicles.iloc[0]


def test_converts_units():
    row = single()
    assert row["battery_percent"] == 50.0
    assert row["range_km"] == 14.5
    assert row["snapshot_ts"] == pd.Timestamp(NOW)


@pytest.mark.parametrize(
    "percent, level",
    [(0, "critical"), (19.9, "critical"), (20, "low"), (39.9, "low"),
     (40, "ok"), (100, "ok"), (None, "unknown"), (float("nan"), "unknown")],
)
def test_battery_level_boundaries(percent, level):
    assert rules.battery_level(percent) == level


@pytest.mark.parametrize("value", [None, "abc", -0.1, 1.5])
def test_invalid_battery_is_kept_as_missing(value):
    row = single(current_fuel_percent=value)
    assert pd.isna(row["battery_percent"])
    assert row["battery_level"] == "unknown"


@pytest.mark.parametrize("value", [None, "abc", -1])
def test_invalid_range_is_missing(value):
    assert pd.isna(single(current_range_meters=value)["range_km"])


@pytest.mark.parametrize(
    "disabled, reserved, available",
    [(False, False, True), (True, False, False), (False, True, False),
     (0, 0, True), (None, False, False), ("false", False, False)],
)
def test_availability_requires_both_flags_explicitly_false(disabled, reserved, available):
    row = single(is_disabled=disabled, is_reserved=reserved)
    assert bool(row["is_available"]) is available


@pytest.mark.parametrize(
    "overrides, reason",
    [({"bike_id": None}, "missing_id"), ({"bike_id": "  "}, "missing_id"),
     ({"lat": None}, "invalid_coordinates"), ({"lon": "x"}, "invalid_coordinates"),
     ({"lat": 0, "lon": 0}, "invalid_coordinates")],
)
def test_rejects_unusable_rows(overrides, reason):
    result = transform_vehicles([vehicle(**overrides)], NOW)
    assert result.vehicles.empty
    assert result.rejected[reason] == 1


def test_deduplicates_keeping_most_recent_report():
    old = vehicle(current_fuel_percent=0.1, last_reported=int(NOW.timestamp()) - 500)
    new = vehicle(current_fuel_percent=0.9)
    result = transform_vehicles([new, old], NOW)
    assert list(result.vehicles["battery_percent"]) == [90.0]
    assert result.rejected["duplicate"] == 1


@pytest.mark.parametrize("value", [None, "abc", int(NOW.timestamp()) + 3600, 10**20])
def test_invalid_report_date_is_missing_and_stale(value):
    row = single(last_reported=value)
    assert pd.isna(row["last_reported"])
    assert bool(row["is_stale"]) is True


def test_old_report_is_stale_and_recent_is_not():
    assert bool(single(last_reported=int(NOW.timestamp()) - 90_000)["is_stale"]) is True
    assert bool(single()["is_stale"]) is False


@pytest.mark.parametrize("raw", [[], ["not-a-dict"], [{}]])
def test_empty_or_malformed_input(raw):
    result = transform_vehicles(raw, NOW)
    assert result.vehicles.empty
    assert "battery_percent" in result.vehicles.columns


def test_does_not_mutate_input():
    raw = [vehicle()]
    transform_vehicles(raw, NOW)
    assert raw == [vehicle()]


def test_transform_weather_normalises_and_tolerates_missing_values():
    payload = {"current": {"time": "2026-12-04T13:00", "temperature_2m": "7.5",
                           "relative_humidity_2m": None, "wind_speed_10m": "n/a"}}
    assert transform_weather(payload, NOW) == {
        "snapshot_ts": NOW,
        "observed_at": datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc),
        "temperature_c": 7.5,
        "humidity_percent": None,
        "precipitation_mm": None,
        "wind_speed_kmh": None,
    }


@pytest.mark.parametrize("value", [None, "not-a-date"])
def test_transform_weather_invalid_observation_time(value):
    assert transform_weather({"current": {"time": value}}, NOW)["observed_at"] is None
