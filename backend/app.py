"""Construction de l'application FastAPI."""
from __future__ import annotations

import logging
import time
from typing import Any

import psycopg
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from prometheus_client import CONTENT_TYPE_LATEST
from starlette.exceptions import HTTPException

from backend.metrics import Metrics
from backend.rate_limit import RateLimiter
from backend.responses import failure
from backend.routes import router

logger = logging.getLogger(__name__)

# Les sondes et la supervision ne doivent jamais être bloquées.
UNLIMITED_PREFIXES = ("/api/health", "/metrics")
DEFAULT_RATE_LIMIT = 300


def _add_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return failure(exc.status_code, str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        details = [{"field": str(e["loc"][-1]), "message": e["msg"]} for e in exc.errors()]
        return failure(422, "Paramètres invalides.", details)

    @app.exception_handler(psycopg.Error)
    async def database_error(request: Request, exc: psycopg.Error):
        logger.error("Erreur base de données sur %s", request.url.path, exc_info=exc)
        return failure(503, "Base de données indisponible.")

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        logger.error("Erreur inattendue sur %s", request.url.path, exc_info=exc)
        return failure(500, "Erreur interne.")


def create_app(repository: Any, rate_limit: int = DEFAULT_RATE_LIMIT) -> FastAPI:
    app = FastAPI(title="Real-Time Urban Mobility Intelligence", version="1.0.0")
    app.state.repository = repository
    metrics = Metrics()
    limiter = RateLimiter(rate_limit)
    _add_error_handlers(app)
    app.include_router(router)

    @app.middleware("http")
    async def observe(request: Request, call_next):
        started = time.perf_counter()
        client = request.client.host if request.client else "unknown"
        status = 500
        try:
            if request.url.path.startswith(UNLIMITED_PREFIXES) or limiter.allow(client):
                response = await call_next(request)
            else:
                response = failure(429, "Trop de requêtes, réessayez dans une minute.")
            status = response.status_code
            return response
        finally:
            # Le modèle de route évite une série par identifiant de véhicule.
            route = getattr(request.scope.get("route"), "path", "unmatched")
            metrics.requests.labels(request.method, route, status).inc()
            metrics.latency.labels(route).observe(time.perf_counter() - started)

    @app.get("/metrics", include_in_schema=False)
    def prometheus_metrics() -> Response:
        return Response(metrics.render(app.state.repository), media_type=CONTENT_TYPE_LATEST)

    return app
