"""Conversion d'une collecte en lignes prêtes à stocker."""
from __future__ import annotations

import zlib
from datetime import datetime
from typing import Any

import pandas as pd

# Découpe chaque journée en partitions Cassandra de taille bornée.
BUCKETS = 16


def vehicle_rows(vehicles: pd.DataFrame) -> list[dict[str, Any]]:
    """Types Python natifs ; toute valeur manquante devient None."""
    clean = vehicles.astype(object).where(vehicles.notna(), None)
    return [
        {
            key: value.to_pydatetime() if isinstance(value, pd.Timestamp) else value
            for key, value in row.items()
        }
        for row in clean.to_dict("records")
    ]


def history_rows(vehicles: pd.DataFrame) -> list[dict[str, Any]]:
    return [
        {
            **row,
            "day": row["snapshot_ts"].date(),
            "bucket": zlib.crc32(row["bike_id"].encode()) % BUCKETS,
        }
        for row in vehicle_rows(vehicles)
    ]


def _mean(series: pd.Series) -> float | None:
    value = series.mean()
    return None if pd.isna(value) else round(float(value), 2)


def kpis(vehicles: pd.DataFrame, collected_at: datetime) -> dict[str, Any]:
    levels = vehicles["battery_level"]
    return {
        "snapshot_ts": collected_at,
        "total": len(vehicles),
        "available": int(vehicles["is_available"].sum()),
        "disabled": int(vehicles["is_disabled"].fillna(False).sum()),
        "reserved": int(vehicles["is_reserved"].fillna(False).sum()),
        "critical": int((levels == "critical").sum()),
        "low": int((levels == "low").sum()),
        "ok": int((levels == "ok").sum()),
        "avg_battery_percent": _mean(vehicles["battery_percent"]),
        "avg_range_km": _mean(vehicles["range_km"]),
    }
