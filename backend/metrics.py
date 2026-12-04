"""Métriques Prometheus de l'API et de l'ingestion."""
from __future__ import annotations

import logging
from typing import Any

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, generate_latest

logger = logging.getLogger(__name__)


class Metrics:
    def __init__(self) -> None:
        self.registry = CollectorRegistry()
        self.requests = Counter(
            "mobility_http_requests", "Requêtes HTTP",
            ["method", "route", "status"], registry=self.registry,
        )
        self.latency = Histogram(
            "mobility_http_request_duration_seconds", "Durée des requêtes HTTP",
            ["route"], registry=self.registry,
        )
        self.database_up = Gauge(
            "mobility_database_up", "PostgreSQL joignable (1) ou non (0)", registry=self.registry
        )
        self.last_ingestion = Gauge(
            "mobility_last_successful_ingestion_timestamp_seconds",
            "Date de la dernière collecte chargée", registry=self.registry,
        )
        self.last_status = Gauge(
            "mobility_last_ingestion_success",
            "1 si la dernière collecte a entièrement réussi", registry=self.registry,
        )

    def render(self, repository: Any) -> bytes:
        try:
            last = repository.latest_success_time()
            run = repository.latest_run()
            self.database_up.set(1)
            if last:
                self.last_ingestion.set(last.timestamp())
            if run:
                self.last_status.set(1 if run["status"] == "success" else 0)
        except Exception:
            logger.exception("Métriques d'ingestion indisponibles.")
            self.database_up.set(0)
        return generate_latest(self.registry)
