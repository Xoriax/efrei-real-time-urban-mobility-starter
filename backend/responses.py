"""Enveloppe commune à toutes les réponses JSON."""
from __future__ import annotations

from typing import Any

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse


def ok(data: Any, meta: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"success": True, "data": data, "error": None, "meta": meta}


def failure(status: int, message: str, details: Any = None) -> JSONResponse:
    body = {"success": False, "data": None, "error": message, "meta": details}
    return JSONResponse(jsonable_encoder(body), status_code=status)
