"""Seul point d'accès du dashboard aux données : l'API REST."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import requests

PAGE_SIZE = 10_000
TIMEOUT_SECONDS = 15


class ApiError(RuntimeError):
    """L'API est injoignable ou a répondu par une erreur."""


class ApiClient:
    def __init__(self, base_url: str, get: Callable[..., Any] = requests.get):
        self._base_url = base_url.rstrip("/")
        self._get = get

    def _request(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
        """Retourne l'enveloppe JSON, ou None quand la donnée n'existe pas (404)."""
        try:
            response = self._get(
                f"{self._base_url}{path}", params=params, timeout=TIMEOUT_SECONDS
            )
        except requests.RequestException as exc:
            raise ApiError("API injoignable.") from exc
        if response.status_code == 404:
            return None
        try:
            body = response.json()
        except ValueError as exc:
            raise ApiError(f"Réponse invalide de l'API ({response.status_code}).") from exc
        if response.status_code != 200:
            raise ApiError(body.get("error") or f"Erreur API {response.status_code}.")
        return body

    def _data(self, path: str, params: dict[str, Any] | None = None) -> Any:
        body = self._request(path, params)
        return None if body is None else body["data"]

    def vehicles(self, filters: dict[str, Any]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        while True:
            page = {**filters, "limit": PAGE_SIZE, "offset": len(rows)}
            body = self._request("/api/vehicles", page)
            if body is None:
                return rows
            rows = rows + body["data"]
            if not body["data"] or len(rows) >= body["meta"]["total"]:
                return rows

    def vehicle_types(self) -> list[str]:
        return self._data("/api/vehicle-types") or []

    def history(self, hours: int) -> list[dict[str, Any]]:
        start = datetime.now(timezone.utc) - timedelta(hours=hours)
        return self._data("/api/history", {"from": start.isoformat(), "limit": 5000}) or []

    def latest_run(self) -> dict[str, Any] | None:
        return self._data("/api/ingestion/latest")

    def weather(self) -> dict[str, Any] | None:
        return self._data("/api/weather")
