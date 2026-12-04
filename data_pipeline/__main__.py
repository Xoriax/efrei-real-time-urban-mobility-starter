"""Exécute une collecte et affiche son résumé : python -m data_pipeline"""
from __future__ import annotations

import json
import logging
import sys

from data_pipeline.pipeline import collect
from starter.api.dott_api import GBFSError


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        snapshot = collect()
    except GBFSError as exc:
        logging.error("Collecte impossible : %s", exc)
        return 1

    summary = {
        "collected_at": snapshot.collected_at.isoformat(),
        "vehicles": len(snapshot.vehicles),
        "available": int(snapshot.vehicles["is_available"].sum()),
        "battery_levels": snapshot.vehicles["battery_level"].value_counts().to_dict(),
        "stale": int(snapshot.vehicles["is_stale"].sum()),
        "rejected": snapshot.rejected,
        "weather": snapshot.weather,
        "errors": snapshot.errors,
    }
    sys.stdout.write(json.dumps(summary, indent=2, default=str) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
