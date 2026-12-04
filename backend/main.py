"""Point d'entrée : uvicorn backend.main:create --factory"""
from __future__ import annotations

import logging
import os

from dotenv import load_dotenv
from fastapi import FastAPI

from backend.app import DEFAULT_RATE_LIMIT, create_app
from backend.repository import Repository
from data_pipeline.config import Settings
from data_pipeline.postgres_store import connector


def create() -> FastAPI:
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    repository = Repository(connector(Settings.from_env(os.environ)))
    limit = int(os.environ.get("API_RATE_LIMIT_PER_MINUTE", DEFAULT_RATE_LIMIT))
    return create_app(repository, rate_limit=limit)
