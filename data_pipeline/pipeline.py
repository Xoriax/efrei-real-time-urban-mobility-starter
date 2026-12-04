"""Orchestration d'une collecte : extraction puis transformation."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable

import pandas as pd

from data_pipeline.extract import with_retry
from data_pipeline.transform import transform_vehicles, transform_weather
from starter.api.dott_api import GBFSError, get_vehicles
from starter.api.weather_api import WeatherAPIError, get_current_weather

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Snapshot:
    collected_at: datetime
    vehicles: pd.DataFrame
    rejected: dict[str, int]
    weather: dict[str, Any] | None
    errors: tuple[str, ...] = ()


def collect(
    fetch_vehicles: Callable[[], list[dict[str, Any]]] = get_vehicles,
    fetch_weather: Callable[[], dict[str, Any]] = get_current_weather,
    now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    sleep: Callable[[float], None] = time.sleep,
) -> Snapshot:
    """Collecte les deux sources.

    Une panne Dott fait échouer la collecte (GBFSError). La météo n'est qu'un
    enrichissement : sa panne est journalisée et signalée dans `errors`.
    """
    raw_vehicles = with_retry(fetch_vehicles, GBFSError, sleep=sleep)
    collected_at = now()
    result = transform_vehicles(raw_vehicles, collected_at)

    weather, errors = None, ()
    try:
        payload = with_retry(fetch_weather, WeatherAPIError, sleep=sleep)
        weather = transform_weather(payload, collected_at)
    except WeatherAPIError as exc:
        logger.error("Météo indisponible : %s", exc)
        errors = (str(exc),)

    return Snapshot(collected_at, result.vehicles, result.rejected, weather, errors)
