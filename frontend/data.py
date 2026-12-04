"""Calculs du dashboard, sans dépendance à Streamlit."""
from __future__ import annotations

from typing import Any

import pandas as pd

MAX_RANGE_KM = 120
PARIS = "Europe/Paris"
LEVEL_LABELS = {
    "critical": "Critique (< 20 %)",
    "low": "Faible (20 à 40 %)",
    "ok": "Correct (≥ 40 %)",
    "unknown": "Inconnu",
}
COLUMNS = [
    "bike_id", "vehicle_type_id", "lat", "lon", "battery_percent", "battery_level",
    "range_km", "is_disabled", "is_reserved", "is_available", "last_reported",
]


def to_frame(vehicles: list[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame(vehicles, columns=COLUMNS)
    numbers = {name: pd.to_numeric(frame[name]) for name in ("battery_percent", "range_km")}
    flags = {
        name: frame[name].astype("boolean")
        for name in ("is_disabled", "is_reserved", "is_available")
    }
    return frame.assign(**numbers, **flags)


def _mean(series: pd.Series) -> float | None:
    value = series.mean()
    return None if pd.isna(value) else round(float(value), 1)


def kpis(frame: pd.DataFrame) -> dict[str, Any]:
    return {
        "total": len(frame),
        "available": int(frame["is_available"].sum()),
        "avg_battery": _mean(frame["battery_percent"]),
        "critical": int((frame["battery_level"] == "critical").sum()),
        "disabled": int(frame["is_disabled"].sum()),
        "reserved": int(frame["is_reserved"].sum()),
        "avg_range": _mean(frame["range_km"]),
    }


def level_counts(frame: pd.DataFrame) -> pd.DataFrame:
    counts = frame["battery_level"].value_counts().reindex(list(LEVEL_LABELS), fill_value=0)
    return pd.DataFrame({
        "level": counts.index,
        "label": [LEVEL_LABELS[level] for level in counts.index],
        "count": counts.to_numpy(),
    })


def _status(row: Any) -> str:
    """Un véhicule n'a qu'un statut : désactivé prime sur réservé."""
    if pd.notna(row.is_disabled) and row.is_disabled:
        return "Désactivé"
    if pd.notna(row.is_reserved) and row.is_reserved:
        return "Réservé"
    return "Disponible" if row.is_available else "Inconnu"


def status_counts(frame: pd.DataFrame) -> pd.DataFrame:
    statuses = pd.Series([_status(row) for row in frame.itertuples()], dtype="object")
    return statuses.value_counts().rename_axis("status").reset_index(name="count")


def type_counts(frame: pd.DataFrame) -> pd.DataFrame:
    return frame["vehicle_type_id"].value_counts().rename_axis("type").reset_index(name="count")


def history_frame(points: list[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame(points)
    if frame.empty:
        return frame
    times = pd.to_datetime(frame["snapshot_ts"], utc=True).dt.tz_convert(PARIS)
    return frame.assign(snapshot_ts=times)


def local_time(value: str) -> str:
    return pd.Timestamp(value).tz_convert(PARIS).strftime("%d/%m/%Y %H:%M")


def filter_params(
    battery_below: int, range_km: tuple[int, int], availability: str, vehicle_type: str
) -> dict[str, Any]:
    """Traduit les filtres de l'écran en paramètres d'API ; seuls les actifs sont envoyés."""
    low, high = range_km
    params = {
        "battery_below": battery_below if battery_below < 100 else None,
        "min_range_km": low if low > 0 else None,
        "max_range_km": high if high < MAX_RANGE_KM else None,
        "available": {"Disponibles": "true", "Indisponibles": "false"}.get(availability),
        "vehicle_type": vehicle_type if vehicle_type != "Tous" else None,
    }
    return {key: value for key, value in params.items() if value is not None}
