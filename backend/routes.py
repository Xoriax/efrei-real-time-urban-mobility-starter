"""Endpoints REST sous /api."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request

from backend.repository import VehicleFilters
from backend.responses import failure, ok

MAX_VEHICLES = 10_000
MAX_HISTORY_POINTS = 5_000
MAX_HISTORY_PERIOD = timedelta(days=31)
IDENTIFIER = r"^[A-Za-z0-9_.:-]{1,64}$"

router = APIRouter(prefix="/api")


def get_repository(request: Request) -> Any:
    return request.app.state.repository


Repo = Annotated[Any, Depends(get_repository)]
Percent = Annotated[float | None, Query(ge=0, le=100)]
Distance = Annotated[float | None, Query(ge=0)]


def _found(value: Any, message: str) -> dict[str, Any]:
    if value is None:
        raise HTTPException(404, message)
    return ok(value)


def vehicle_filters(
    battery_below: Percent = None,
    battery_min: Percent = None,
    min_range_km: Distance = None,
    max_range_km: Distance = None,
    available: bool | None = None,
    vehicle_type: Annotated[str | None, Query(pattern=IDENTIFIER)] = None,
) -> VehicleFilters:
    if battery_below is not None and battery_min is not None and battery_min >= battery_below:
        raise HTTPException(422, "battery_min doit être inférieur à battery_below.")
    if min_range_km is not None and max_range_km is not None and min_range_km > max_range_km:
        raise HTTPException(422, "min_range_km doit être inférieur ou égal à max_range_km.")
    return VehicleFilters(
        battery_below, battery_min, min_range_km, max_range_km, available, vehicle_type
    )


@router.get("/health", summary="Disponibilité : API et base de données")
def health(repository: Repo):
    try:
        repository.ping()
    except Exception:
        return failure(503, "Base de données indisponible.")
    return ok({"database": "up"})


@router.get("/health/live", summary="Vivacité du processus, sans dépendance")
def live():
    return ok({"status": "alive"})


@router.get("/vehicles", summary="Véhicules courants filtrés et paginés")
def vehicles(
    repository: Repo,
    filters: Annotated[VehicleFilters, Depends(vehicle_filters)],
    limit: Annotated[int, Query(ge=1, le=MAX_VEHICLES)] = 500,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    rows, total = repository.vehicles(filters, limit, offset)
    return ok(rows, {"total": total, "limit": limit, "offset": offset})


@router.get("/vehicles/{bike_id}", summary="Fiche d'un véhicule")
def vehicle(repository: Repo, bike_id: Annotated[str, Path(pattern=IDENTIFIER)]):
    return _found(repository.vehicle(bike_id), "Véhicule introuvable.")


@router.get("/vehicle-types", summary="Types de véhicules présents")
def vehicle_types(repository: Repo):
    return ok(repository.vehicle_types())


@router.get("/kpis", summary="Indicateurs de la dernière collecte")
def kpis(repository: Repo):
    return _found(repository.latest_kpis(), "Aucune collecte disponible.")


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


@router.get("/history", summary="Évolution des indicateurs (24 h par défaut, 31 jours max)")
def history(
    repository: Repo,
    start: Annotated[datetime | None, Query(alias="from")] = None,
    end: Annotated[datetime | None, Query(alias="to")] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_HISTORY_POINTS)] = 1000,
):
    end = _utc(end) if end else datetime.now(timezone.utc)
    start = _utc(start) if start else end - timedelta(hours=24)
    if start >= end or end - start > MAX_HISTORY_PERIOD:
        raise HTTPException(422, "Période invalide : 'from' avant 'to', 31 jours au plus.")
    return ok(repository.history(start, end, limit))


@router.get("/weather", summary="Dernières conditions météo")
def weather(repository: Repo):
    return _found(repository.latest_weather(), "Aucune donnée météo.")


@router.get("/ingestion/latest", summary="Résultat de la dernière collecte")
def latest_ingestion(repository: Repo):
    return _found(repository.latest_run(), "Aucune collecte enregistrée.")
