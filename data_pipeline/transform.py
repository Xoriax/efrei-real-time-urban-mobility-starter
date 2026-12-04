"""Nettoyage et normalisation des données brutes Dott et Open-Meteo."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

import pandas as pd

from data_pipeline import rules

SOURCE_COLUMNS = [
    "bike_id", "vehicle_type_id", "lat", "lon", "current_fuel_percent",
    "current_range_meters", "is_disabled", "is_reserved", "last_reported",
]

WEATHER_FIELDS = {
    "temperature_c": "temperature_2m",
    "humidity_percent": "relative_humidity_2m",
    "precipitation_mm": "precipitation",
    "wind_speed_kmh": "wind_speed_10m",
}


@dataclass(frozen=True)
class TransformResult:
    vehicles: pd.DataFrame
    rejected: dict[str, int]


def _numbers(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").astype("float64")


def _flags(series: pd.Series) -> pd.Series:
    """Accepte True/False/0/1 ; toute autre valeur devient manquante."""
    def parse(value: Any) -> bool | None:
        return bool(value) if isinstance(value, (bool, int, float)) and value in (0, 1) else None

    return pd.Series([parse(v) for v in series], index=series.index, dtype="boolean")


def _report_dates(series: pd.Series, collected_at: datetime) -> pd.Series:
    """Convertit les timestamps Unix ; les dates absurdes ou futures sont écartées."""
    latest = collected_at.timestamp() + rules.CLOCK_SKEW_SECONDS
    seconds = _numbers(series)
    return pd.to_datetime(seconds.where(seconds.between(0, latest)), unit="s", utc=True)


def _normalise(raw: pd.DataFrame, collected_at: datetime) -> pd.DataFrame:
    fraction = _numbers(raw["current_fuel_percent"])
    battery = (fraction.where(fraction.between(0, 1)) * 100).round(2)
    meters = _numbers(raw["current_range_meters"])
    disabled = _flags(raw["is_disabled"])
    reserved = _flags(raw["is_reserved"])
    reported = _report_dates(raw["last_reported"], collected_at)
    age = (pd.Timestamp(collected_at) - reported).dt.total_seconds()

    return pd.DataFrame({
        "bike_id": raw["bike_id"].astype("string").str.strip(),
        "vehicle_type_id": raw["vehicle_type_id"].astype("string").fillna("unknown"),
        "lat": _numbers(raw["lat"]),
        "lon": _numbers(raw["lon"]),
        "battery_percent": battery,
        "battery_level": [rules.battery_level(v) for v in battery],
        "range_km": (meters.where(meters >= 0) / 1000).round(3),
        "is_disabled": disabled,
        "is_reserved": reserved,
        # Estimation : un état inconnu n'est jamais considéré comme disponible.
        "is_available": (~disabled & ~reserved).fillna(False).astype(bool),
        "last_reported": reported,
        "is_stale": age.isna() | (age > rules.STALE_AFTER_SECONDS),
        "snapshot_ts": pd.Timestamp(collected_at),
    })


def transform_vehicles(
    raw_vehicles: list[dict[str, Any]], collected_at: datetime
) -> TransformResult:
    """Valide, convertit et déduplique les véhicules d'une collecte."""
    records = [item for item in raw_vehicles if isinstance(item, dict)]
    frame = _normalise(pd.DataFrame(records, columns=SOURCE_COLUMNS), collected_at)

    has_id = frame["bike_id"].fillna("") != ""
    in_area = (
        frame["lat"].between(*rules.LAT_BOUNDS) & frame["lon"].between(*rules.LON_BOUNDS)
    )
    valid = frame[has_id & in_area]
    unique = (
        valid.sort_values("last_reported", na_position="first")
        .drop_duplicates("bike_id", keep="last")
        .reset_index(drop=True)
    )
    rejected = {
        "malformed": len(raw_vehicles) - len(records),
        "missing_id": int((~has_id).sum()),
        "invalid_coordinates": int((has_id & ~in_area).sum()),
        "duplicate": len(valid) - len(unique),
    }
    return TransformResult(vehicles=unique, rejected=rejected)


def _optional_float(value: Any) -> float | None:
    number = pd.to_numeric(value, errors="coerce")
    return None if pd.isna(number) else float(number)


def _paris_time_to_utc(value: Any) -> datetime | None:
    """Open-Meteo renvoie l'heure locale demandée (Europe/Paris), sans fuseau."""
    local = pd.to_datetime(value, errors="coerce")
    if pd.isna(local):
        return None
    aware = local.tz_localize("Europe/Paris", ambiguous=True, nonexistent="shift_forward")
    return aware.tz_convert("UTC").to_pydatetime()


def transform_weather(payload: dict[str, Any], collected_at: datetime) -> dict[str, Any]:
    """Normalise la section 'current' d'Open-Meteo."""
    current = payload["current"]
    values = {name: _optional_float(current.get(key)) for name, key in WEATHER_FIELDS.items()}
    return {"snapshot_ts": collected_at,
            "observed_at": _paris_time_to_utc(current.get("time")),
            **values}
