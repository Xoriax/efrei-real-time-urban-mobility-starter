"""Tests sur une vraie base PostgreSQL, dans un schéma jetable.

Ils sont ignorés sans RUN_INTEGRATION=1 (variables POSTGRES_* requises).
"""
import os
import uuid
from datetime import datetime, timedelta, timezone

import psycopg
import pytest
from dotenv import dotenv_values

from backend.repository import Repository, VehicleFilters
from data_pipeline.config import Settings
from data_pipeline.pipeline import Snapshot
from data_pipeline.postgres_store import PostgresStore, connector
from data_pipeline.transform import transform_vehicles

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_INTEGRATION") != "1", reason="RUN_INTEGRATION=1 non défini"
)

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def connect():
    settings = Settings.from_env({**dotenv_values(".env"), **os.environ})
    schema = f"test_{uuid.uuid4().hex}"
    base = connector(settings)
    with base() as connection:
        connection.execute(f"CREATE SCHEMA {schema}")

    def scoped():
        connection = base()
        connection.execute(f"SET search_path TO {schema}")
        connection.commit()
        return connection

    yield scoped
    with base() as connection:
        connection.execute(f"DROP SCHEMA {schema} CASCADE")


def snapshot(at, batteries):
    raw = [
        {"bike_id": f"b{i}", "vehicle_type_id": "dott_bicycle", "lat": 48.85, "lon": 2.35,
         "current_fuel_percent": value, "current_range_meters": value * 10000,
         "is_disabled": False, "is_reserved": i == 0}
        for i, value in enumerate(batteries)
    ]
    weather = {"snapshot_ts": at, "observed_at": at, "temperature_c": 5.0,
               "humidity_percent": 80.0, "precipitation_mm": 0.0, "wind_speed_kmh": 3.0}
    return Snapshot(at, transform_vehicles(raw, at).vehicles, {}, weather)


def test_pipeline_writes_are_readable_by_the_api(connect):
    store = PostgresStore(connect)
    store.init_schema()
    repository = Repository(connect)
    assert repository.latest_kpis() is None

    store.save(snapshot(NOW - timedelta(hours=1), [0.9, 0.9, 0.9, 0.9]))
    store.save(snapshot(NOW, [0.1, 0.15, 0.8]))
    store.record_run(NOW, "success", 3, {"duplicate": 0}, [])
    repository.ping()

    rows, total = repository.vehicles(VehicleFilters(), 2, 0)
    assert total == 3 and len(rows) == 2

    filters = VehicleFilters(
        battery_below=20, battery_min=5, min_range_km=0.5, max_range_km=5,
        available=True, vehicle_type="dott_bicycle",
    )
    rows, total = repository.vehicles(filters, 100, 0)
    assert [row["bike_id"] for row in rows] == ["b1"] and total == 1

    assert repository.vehicle("b2")["battery_percent"] == 80.0
    assert repository.vehicle("b3") is None
    assert repository.vehicle_types() == ["dott_bicycle"]
    assert repository.latest_kpis()["critical"] == 2
    history = repository.history(NOW - timedelta(days=1), NOW, 10)
    assert [row["total"] for row in history] == [4, 3]
    assert repository.latest_weather()["temperature_c"] == 5.0
    assert repository.latest_run()["status"] == "success"
    assert repository.latest_success_time() == NOW


def test_failed_save_keeps_previous_fleet(connect):
    store = PostgresStore(connect)
    store.init_schema()
    store.save(snapshot(NOW, [0.5]))
    broken = snapshot(NOW + timedelta(minutes=10), [0.5])
    broken = Snapshot(broken.collected_at, broken.vehicles, {}, {"snapshot_ts": NOW})
    with pytest.raises(psycopg.Error):
        store.save(broken)
    assert Repository(connect).vehicle("b0")["snapshot_ts"] == NOW
