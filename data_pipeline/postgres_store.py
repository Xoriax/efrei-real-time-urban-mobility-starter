"""Chargement PostgreSQL : état courant, agrégats, météo et journal des collectes."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import psycopg
from psycopg.types.json import Json

from data_pipeline import records
from data_pipeline.config import Settings
from data_pipeline.pipeline import Snapshot

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "database" / "postgres.sql"

VEHICLE_COLUMNS = (
    "bike_id", "vehicle_type_id", "lat", "lon", "battery_percent", "battery_level",
    "range_km", "is_disabled", "is_reserved", "is_available", "last_reported",
    "is_stale", "snapshot_ts",
)
KPI_COLUMNS = (
    "snapshot_ts", "total", "available", "disabled", "reserved", "critical", "low",
    "ok", "avg_battery_percent", "avg_range_km",
)
WEATHER_COLUMNS = (
    "snapshot_ts", "observed_at", "temperature_c", "humidity_percent",
    "precipitation_mm", "wind_speed_kmh",
)


def _insert(table: str, columns: tuple[str, ...]) -> str:
    """Construit un INSERT à partir de constantes ; les valeurs restent paramétrées."""
    values = ", ".join(f"%({column})s" for column in columns)
    return f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({values})"


INSERT_VEHICLE = _insert("vehicles_current", VEHICLE_COLUMNS)
INSERT_KPIS = _insert("snapshot_kpis", KPI_COLUMNS) + " ON CONFLICT (snapshot_ts) DO NOTHING"
INSERT_WEATHER = _insert("weather", WEATHER_COLUMNS) + " ON CONFLICT (snapshot_ts) DO NOTHING"
INSERT_RUN = _insert("ingestion_runs", ("started_at", "status", "vehicles", "rejected", "errors"))


def connector(settings: Settings) -> Callable[[], Any]:
    return lambda: psycopg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        dbname=settings.postgres_db,
        user=settings.postgres_user,
        password=settings.postgres_password,
        connect_timeout=10,
    )


class PostgresStore:
    def __init__(self, connect: Callable[[], Any]):
        self._connect = connect

    def init_schema(self) -> None:
        with self._connect() as connection:
            connection.execute(SCHEMA_PATH.read_text(encoding="utf-8"))

    def save(self, snapshot: Snapshot) -> None:
        """Remplace la flotte courante en une transaction : les lecteurs
        voient l'ancienne ou la nouvelle, jamais un mélange."""
        with self._connect() as connection, connection.transaction():
            with connection.cursor() as cursor:
                cursor.execute("DELETE FROM vehicles_current")
                cursor.executemany(INSERT_VEHICLE, records.vehicle_rows(snapshot.vehicles))
                cursor.execute(INSERT_KPIS, records.kpis(snapshot.vehicles, snapshot.collected_at))
                if snapshot.weather:
                    cursor.execute(INSERT_WEATHER, snapshot.weather)

    def record_run(
        self,
        started_at: datetime,
        status: str,
        vehicles: int,
        rejected: dict[str, int],
        errors: list[str],
    ) -> None:
        with self._connect() as connection:
            connection.execute(INSERT_RUN, {
                "started_at": started_at,
                "status": status,
                "vehicles": vehicles,
                "rejected": Json(rejected),
                "errors": Json(errors),
            })
