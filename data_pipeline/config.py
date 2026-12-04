"""Configuration lue dans les variables d'environnement."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Mapping

CONSISTENCY_LEVELS = ("ONE", "QUORUM", "LOCAL_QUORUM", "ALL")
NAME_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,47}")
MIN_INTERVAL_SECONDS = 300  # ttl annoncé par le flux Dott


class ConfigError(ValueError):
    """Variable d'environnement absente ou invalide."""


@dataclass(frozen=True)
class Settings:
    postgres_password: str = field(repr=False)
    postgres_host: str
    postgres_port: int
    postgres_db: str
    postgres_user: str
    cassandra_hosts: tuple[str, ...]
    cassandra_port: int
    cassandra_dc: str
    cassandra_keyspace: str
    cassandra_rf: int
    cassandra_consistency: str
    interval_seconds: int

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "Settings":
        if not env.get("POSTGRES_PASSWORD"):
            raise ConfigError("POSTGRES_PASSWORD est obligatoire.")
        return cls(
            postgres_password=env["POSTGRES_PASSWORD"],
            postgres_host=env.get("POSTGRES_HOST", "localhost"),
            postgres_port=_integer(env, "POSTGRES_PORT", 5432, 1),
            postgres_db=env.get("POSTGRES_DB", "mobility"),
            postgres_user=env.get("POSTGRES_USER", "mobility"),
            cassandra_hosts=tuple(env.get("CASSANDRA_HOSTS", "localhost").split(",")),
            cassandra_port=_integer(env, "CASSANDRA_PORT", 9042, 1),
            # Ces deux noms sont insérés dans du CQL : format strictement contrôlé.
            cassandra_dc=_name(env, "CASSANDRA_DC", "datacenter1"),
            cassandra_keyspace=_name(env, "CASSANDRA_KEYSPACE", "mobility"),
            cassandra_rf=_integer(env, "CASSANDRA_RF", 1, 1),
            cassandra_consistency=_consistency(env),
            interval_seconds=_integer(env, "COLLECT_INTERVAL_SECONDS", 600, MIN_INTERVAL_SECONDS),
        )


def _integer(env: Mapping[str, str], name: str, default: int, minimum: int) -> int:
    try:
        value = int(env.get(name, default))
    except ValueError as exc:
        raise ConfigError(f"{name} doit être un entier.") from exc
    if value < minimum:
        raise ConfigError(f"{name} doit être au moins égal à {minimum}.")
    return value


def _name(env: Mapping[str, str], name: str, default: str) -> str:
    value = env.get(name, default)
    if not NAME_PATTERN.fullmatch(value):
        raise ConfigError(f"{name} contient des caractères non autorisés.")
    return value


def _consistency(env: Mapping[str, str]) -> str:
    value = env.get("CASSANDRA_CONSISTENCY", "ONE").upper()
    if value not in CONSISTENCY_LEVELS:
        raise ConfigError(f"CASSANDRA_CONSISTENCY doit valoir {', '.join(CONSISTENCY_LEVELS)}.")
    return value
