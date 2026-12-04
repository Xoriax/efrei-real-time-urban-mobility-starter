from datetime import date, datetime, timezone

from data_pipeline import records
from data_pipeline.transform import transform_vehicles

NOW = datetime(2026, 12, 4, 23, 30, tzinfo=timezone.utc)


def frame(*overrides):
    base = {"lat": 48.85, "lon": 2.35, "current_fuel_percent": 0.5,
            "current_range_meters": 10000, "is_disabled": False, "is_reserved": False}
    raw = [{**base, "bike_id": f"b{i}", **o} for i, o in enumerate(overrides)]
    return transform_vehicles(raw, NOW).vehicles


def test_vehicle_rows_use_native_types_and_none_for_missing():
    row = records.vehicle_rows(frame({"current_fuel_percent": None, "is_disabled": None}))[0]
    assert row["battery_percent"] is None
    assert row["is_disabled"] is None
    assert row["last_reported"] is None
    assert row["is_available"] is False
    assert type(row["snapshot_ts"]) is datetime
    assert type(row["lat"]) is float


def test_kpis():
    vehicles = frame({"current_fuel_percent": 0.1, "is_disabled": True},
                     {"current_fuel_percent": 0.3, "is_reserved": True},
                     {"current_fuel_percent": 0.8})
    assert records.kpis(vehicles, NOW) == {
        "snapshot_ts": NOW, "total": 3, "available": 1, "disabled": 1, "reserved": 1,
        "critical": 1, "low": 1, "ok": 1,
        "avg_battery_percent": 40.0, "avg_range_km": 10.0,
    }


def test_kpis_without_any_value():
    result = records.kpis(frame(), NOW)
    assert result["total"] == 0
    assert result["avg_battery_percent"] is None


def test_history_rows_carry_a_stable_partition():
    first = records.history_rows(frame({}))[0]
    again = records.history_rows(frame({}))[0]
    assert first["day"] == date(2026, 12, 4)
    assert 0 <= first["bucket"] < records.BUCKETS
    assert first["bucket"] == again["bucket"]
