"""Collecte et chargement périodiques : python -m data_pipeline.scheduler"""
from __future__ import annotations

import itertools
import logging
import os
import time
from datetime import datetime, timezone
from typing import Any, Callable

from dotenv import load_dotenv

from data_pipeline.cassandra_store import LazyCassandraStore
from data_pipeline.config import Settings
from data_pipeline.pipeline import Snapshot, collect
from data_pipeline.postgres_store import PostgresStore, connector
from starter.api.dott_api import GBFSError

logger = logging.getLogger(__name__)


def _journal(postgres: Any, *run: Any) -> None:
    try:
        postgres.record_run(*run)
    except Exception:
        logger.exception("Journal de collecte impossible à écrire.")


def run_once(
    collect_snapshot: Callable[[], Snapshot],
    postgres: Any,
    cassandra: Any,
    now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> str:
    """Une collecte complète. Retourne 'success', 'partial' ou 'failed'.

    Il n'y a pas de transaction commune aux deux bases : chacune est chargée
    indépendamment et tout échec est journalisé.
    """
    started_at = now()
    try:
        snapshot = collect_snapshot()
    except GBFSError as exc:
        logger.error("Source Dott indisponible : %s", exc)
        _journal(postgres, started_at, "failed", 0, {}, ["source: GBFSError"])
        return "failed"

    if snapshot.vehicles.empty:
        # Un flux vide est une anomalie : on conserve l'état précédent.
        logger.error("Aucun véhicule exploitable, rien n'est chargé.")
        _journal(postgres, started_at, "failed", 0, snapshot.rejected, ["source: empty"])
        return "failed"

    failures = []
    for name, store in (("postgres", postgres), ("cassandra", cassandra)):
        try:
            store.save(snapshot)
        except Exception as exc:
            logger.exception("Chargement %s en échec.", name)
            failures.append(f"{name}: {type(exc).__name__}")

    # Seuls les types d'erreur sont journalisés en base : l'API pourra les exposer.
    errors = failures + [f"source: {warning}" for warning in snapshot.errors]
    if len(failures) == 2:
        status = "failed"
    else:
        status = "partial" if errors else "success"
    _journal(postgres, started_at, status, len(snapshot.vehicles), snapshot.rejected, errors)
    logger.info("Collecte %s : %d véhicules.", status, len(snapshot.vehicles))
    return status


def run_forever(
    job: Callable[[], Any],
    interval_seconds: int,
    sleep: Callable[[float], None] = time.sleep,
    iterations: int | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    counter = itertools.count() if iterations is None else range(iterations)
    for index in counter:
        if index:
            sleep(max(0, interval_seconds - (clock() - started)))
        started = clock()
        try:
            job()
        except Exception:
            logger.exception("Collecte interrompue par une erreur inattendue.")


def main() -> None:
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("cassandra").setLevel(logging.WARNING)
    settings = Settings.from_env(os.environ)
    postgres = PostgresStore(connector(settings))
    cassandra = LazyCassandraStore(settings)

    def job() -> None:
        postgres.init_schema()
        run_once(collect, postgres, cassandra)

    run_forever(job, settings.interval_seconds)


if __name__ == "__main__":
    main()
