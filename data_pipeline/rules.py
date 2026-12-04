"""Règles métier et seuils de qualité des données."""
from __future__ import annotations

import math

# Boîte englobant Paris et la proche banlieue desservie par Dott.
LAT_BOUNDS = (48.75, 48.97)
LON_BOUNDS = (2.15, 2.55)

CRITICAL_BATTERY_PERCENT = 20
LOW_BATTERY_PERCENT = 40

STALE_AFTER_SECONDS = 24 * 3600
CLOCK_SKEW_SECONDS = 300


def battery_level(percent: float | None) -> str:
    """Classe une charge : critical (< 20 %), low (< 40 %), ok, ou unknown."""
    if percent is None or math.isnan(percent):
        return "unknown"
    if percent < CRITICAL_BATTERY_PERCENT:
        return "critical"
    if percent < LOW_BATTERY_PERCENT:
        return "low"
    return "ok"
