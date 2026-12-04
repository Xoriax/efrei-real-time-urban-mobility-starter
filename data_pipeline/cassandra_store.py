"""Chargement Cassandra : historique des snapshots."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from cassandra import ConsistencyLevel
from cassandra.cluster import EXEC_PROFILE_DEFAULT, Cluster, ExecutionProfile
from cassandra.concurrent import execute_concurrent_with_args
from cassandra.policies import DCAwareRoundRobinPolicy, TokenAwarePolicy

from data_pipeline import records
from data_pipeline.config import Settings
from data_pipeline.pipeline import Snapshot

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "database" / "cassandra.cql"
CONCURRENCY = 64
SCHEMA_TIMEOUT_SECONDS = 60

HISTORY_COLUMNS = (
    "day", "bucket", "snapshot_ts", "bike_id", "vehicle_type_id", "lat", "lon",
    "battery_percent", "battery_level", "range_km", "is_disabled", "is_reserved",
    "is_available", "last_reported", "is_stale",
)


def connect(settings: Settings) -> Any:
    profile = ExecutionProfile(
        load_balancing_policy=TokenAwarePolicy(
            DCAwareRoundRobinPolicy(local_dc=settings.cassandra_dc)
        ),
        request_timeout=SCHEMA_TIMEOUT_SECONDS,
    )
    cluster = Cluster(
        list(settings.cassandra_hosts),
        port=settings.cassandra_port,
        execution_profiles={EXEC_PROFILE_DEFAULT: profile},
    )
    try:
        return cluster.connect()
    except Exception:
        cluster.shutdown()
        raise


def _write_many(session: Any, statement: Any, parameters: list[tuple]) -> None:
    execute_concurrent_with_args(
        session, statement, parameters, concurrency=CONCURRENCY, raise_on_first_error=True
    )


class CassandraStore:
    def __init__(
        self,
        session: Any,
        settings: Settings,
        write_many: Callable[[Any, Any, list[tuple]], None] = _write_many,
    ):
        self._session = session
        self._settings = settings
        self._write_many = write_many
        self._statement = None

    def init_schema(self) -> None:
        lines = SCHEMA_PATH.read_text(encoding="utf-8").splitlines()
        script = "\n".join(line for line in lines if not line.startswith("--")).format(
            keyspace=self._settings.cassandra_keyspace,
            datacenter=self._settings.cassandra_dc,
            replication_factor=self._settings.cassandra_rf,
        )
        for statement in script.split(";"):
            if statement.strip():
                self._session.execute(statement)

    def _insert_statement(self) -> Any:
        if self._statement is None:
            marks = ", ".join("?" for _ in HISTORY_COLUMNS)
            statement = self._session.prepare(
                f"INSERT INTO {self._settings.cassandra_keyspace}.vehicle_snapshots "
                f"({', '.join(HISTORY_COLUMNS)}) VALUES ({marks})"
            )
            statement.consistency_level = ConsistencyLevel.name_to_value[
                self._settings.cassandra_consistency
            ]
            self._statement = statement
        return self._statement

    def save(self, snapshot: Snapshot) -> None:
        parameters = [
            tuple(row[column] for column in HISTORY_COLUMNS)
            for row in records.history_rows(snapshot.vehicles)
        ]
        self._write_many(self._session, self._insert_statement(), parameters)


class LazyCassandraStore:
    """Se connecte au premier besoin : Cassandra peut démarrer après le pipeline."""

    def __init__(self, settings: Settings, open_session: Callable[[Settings], Any] = connect):
        self._settings = settings
        self._open_session = open_session
        self._store: CassandraStore | None = None

    def save(self, snapshot: Snapshot) -> None:
        if self._store is None:
            store = CassandraStore(self._open_session(self._settings), self._settings)
            store.init_schema()
            self._store = store
        self._store.save(snapshot)
