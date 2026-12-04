"""Extraction avec reprise sur erreur."""
from __future__ import annotations

import logging
import time
from typing import Callable, TypeVar

T = TypeVar("T")
logger = logging.getLogger(__name__)


def with_retry(
    call: Callable[[], T],
    error: type[Exception],
    attempts: int = 3,
    base_delay: float = 1,
    sleep: Callable[[float], None] = time.sleep,
) -> T:
    """Rejoue `call` avec un délai exponentiel tant qu'elle lève `error`."""
    if attempts < 1:
        raise ValueError("attempts doit être au moins égal à 1.")
    for attempt in range(1, attempts):
        try:
            return call()
        except error as exc:
            logger.warning("Tentative %d/%d échouée : %s", attempt, attempts, exc)
            sleep(base_delay * 2 ** (attempt - 1))
    return call()
