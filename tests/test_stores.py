from contextlib import nullcontext
from datetime import datetime, timezone

import pytest

from data_pipeline import cassandra_store, postgres_store
from data_pipeline.config import ConfigError, Settings
from data_pipeline.pipeline import Snapshot
from data_pipeline.transform import transform_vehicles

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
ENV = {"POSTGRES_PASSWORD": "test-only"}
VEHICLES = transform_vehicles([{"bike_id": "b1", "lat": 48.85, "lon": 2.35}], NOW).vehicles
WEATHER = {"snapshot_ts": NOW, "observed_at": NOW, "temperature_c": 5.0,
           "humidity_percent": 90.0, "precipitation_mm": 0.0, "wind_speed_kmh": 4.0}


class FakeCursor:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, query, params=None):
        self.log.append((query, params))

    def executemany(self, query, params):
        self.log.append((query, list(params)))


class FakeConnection:
    def __init__(self):
        self.log = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def transaction(self):
        return nullcontext()

    def cursor(self):
        return FakeCursor(self.log)

    def execute(self, query, params=None):
        self.log.append((query, params))


def queries(connection):
    return " ".join(query for query, _ in connection.log)


def test_settings_require_password():
    with pytest.raises(ConfigError):
        Settings.from_env({})


@pytest.mark.parametrize("name, value", [
    ("CASSANDRA_KEYSPACE", "bad name; DROP"), ("CASSANDRA_DC", "dc'1"),
    ("CASSANDRA_RF", "0"), ("CASSANDRA_CONSISTENCY", "MOST"),
    ("COLLECT_INTERVAL_SECONDS", "10"), ("POSTGRES_PORT", "abc"),
])
def test_settings_reject_invalid_values(name, value):
    with pytest.raises(ConfigError):
        Settings.from_env({**ENV, name: value})


def test_settings_defaults_hide_password():
    settings = Settings.from_env(ENV)
    assert settings.cassandra_rf == 1
    assert settings.interval_seconds == 600
    assert "test-only" not in repr(settings)


def snapshot(weather=WEATHER):
    return Snapshot(NOW, VEHICLES, {"duplicate": 0}, weather)


def test_postgres_replaces_current_fleet_and_appends_history():
    connection = FakeConnection()
    postgres_store.PostgresStore(lambda: connection).save(snapshot())
    sql = queries(connection)
    assert sql.index("DELETE FROM vehicles_current") < sql.index("INSERT INTO vehicles_current")
    assert "INSERT INTO snapshot_kpis" in sql
    assert "INSERT INTO weather" in sql


def test_postgres_skips_missing_weather():
    connection = FakeConnection()
    postgres_store.PostgresStore(lambda: connection).save(snapshot(weather=None))
    assert "INSERT INTO weather" not in queries(connection)


def test_postgres_schema_and_run_journal():
    connection = FakeConnection()
    store = postgres_store.PostgresStore(lambda: connection)
    store.init_schema()
    store.record_run(NOW, "failed", 0, {}, ["boom"])
    assert "CREATE TABLE IF NOT EXISTS ingestion_runs" in queries(connection)
    assert connection.log[-1][1]["status"] == "failed"


class FakeSession:
    def __init__(self):
        self.executed = []

    def execute(self, query, params=None):
        self.executed.append(query)

    def prepare(self, query):
        self.executed.append(query)
        return type("Prepared", (), {"consistency_level": None})()


def test_cassandra_schema_uses_configured_replication():
    session = FakeSession()
    settings = Settings.from_env({**ENV, "CASSANDRA_RF": "3"})
    cassandra_store.CassandraStore(session, settings).init_schema()
    cql = " ".join(session.executed)
    assert "'datacenter1': 3" in cql
    assert "PRIMARY KEY ((day, bucket), snapshot_ts, bike_id)" in cql


def test_cassandra_writes_one_row_per_vehicle_once_prepared():
    session, calls = FakeSession(), []
    store = cassandra_store.CassandraStore(
        session, Settings.from_env(ENV),
        write_many=lambda s, statement, params: calls.append((statement, params)),
    )
    store.save(snapshot())
    store.save(snapshot())
    assert len(calls[0][1]) == 1
    assert calls[0][0] is calls[1][0]
    assert calls[0][0].consistency_level is not None


def test_lazy_cassandra_connects_once_and_retries_after_failure(monkeypatch):
    attempts = []

    def open_session(settings):
        attempts.append(1)
        if len(attempts) == 1:
            raise ConnectionError("not ready")
        return FakeSession()

    monkeypatch.setattr(cassandra_store.CassandraStore, "save", lambda self, item: None)
    store = cassandra_store.LazyCassandraStore(Settings.from_env(ENV), open_session)
    with pytest.raises(ConnectionError):
        store.save(snapshot())
    store.save(snapshot())
    store.save(snapshot())
    assert len(attempts) == 2
