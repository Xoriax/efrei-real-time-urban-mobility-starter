"""Lectures PostgreSQL de l'API. Toutes les valeurs passent en paramètres."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any, Callable

from psycopg.rows import dict_row


@dataclass(frozen=True)
class VehicleFilters:
    battery_below: float | None = None
    battery_min: float | None = None
    min_range_km: float | None = None
    max_range_km: float | None = None
    available: bool | None = None
    vehicle_type: str | None = None


# Fragments SQL constants : l'entrée utilisateur n'est jamais concaténée.
CLAUSES = {
    "battery_below": "battery_percent < %(battery_below)s",
    "battery_min": "battery_percent >= %(battery_min)s",
    "min_range_km": "range_km >= %(min_range_km)s",
    "max_range_km": "range_km <= %(max_range_km)s",
    "available": "is_available = %(available)s",
    "vehicle_type": "vehicle_type_id = %(vehicle_type)s",
}


class Repository:
    def __init__(self, connect: Callable[[], Any]):
        self._connect = connect

    def _all(self, query: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        with self._connect() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(query, params)
                return cursor.fetchall()

    def _one(self, query: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
        rows = self._all(query, params)
        return rows[0] if rows else None

    def ping(self) -> None:
        self._one("SELECT 1 AS up")

    def vehicles(
        self, filters: VehicleFilters, limit: int, offset: int
    ) -> tuple[list[dict[str, Any]], int]:
        params = {key: value for key, value in asdict(filters).items() if value is not None}
        where = " AND ".join(CLAUSES[key] for key in params) or "TRUE"
        total = self._one(f"SELECT count(*) AS total FROM vehicles_current WHERE {where}", params)
        rows = self._all(
            f"SELECT * FROM vehicles_current WHERE {where} "
            "ORDER BY bike_id LIMIT %(limit)s OFFSET %(offset)s",
            {**params, "limit": limit, "offset": offset},
        )
        return rows, total["total"]

    def vehicle(self, bike_id: str) -> dict[str, Any] | None:
        return self._one(
            "SELECT * FROM vehicles_current WHERE bike_id = %(bike_id)s", {"bike_id": bike_id}
        )

    def vehicle_types(self) -> list[str]:
        rows = self._all(
            "SELECT DISTINCT vehicle_type_id FROM vehicles_current ORDER BY vehicle_type_id"
        )
        return [row["vehicle_type_id"] for row in rows]

    def latest_kpis(self) -> dict[str, Any] | None:
        return self._one("SELECT * FROM snapshot_kpis ORDER BY snapshot_ts DESC LIMIT 1")

    def history(self, start: datetime, end: datetime, limit: int) -> list[dict[str, Any]]:
        """Les `limit` points les plus récents de la période, par ordre chronologique."""
        rows = self._all(
            "SELECT * FROM snapshot_kpis WHERE snapshot_ts BETWEEN %(start)s AND %(end)s "
            "ORDER BY snapshot_ts DESC LIMIT %(limit)s",
            {"start": start, "end": end, "limit": limit},
        )
        return rows[::-1]

    def latest_weather(self) -> dict[str, Any] | None:
        return self._one("SELECT * FROM weather ORDER BY snapshot_ts DESC LIMIT 1")

    def latest_run(self) -> dict[str, Any] | None:
        return self._one(
            "SELECT started_at, status, vehicles, rejected, errors "
            "FROM ingestion_runs ORDER BY id DESC LIMIT 1"
        )

    def latest_success_time(self) -> datetime | None:
        """Dernière collecte ayant mis à jour PostgreSQL."""
        row = self._one("SELECT max(snapshot_ts) AS at FROM snapshot_kpis")
        return row["at"] if row else None
