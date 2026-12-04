# Data Pipeline

```bash
python -m data_pipeline             # une collecte réelle, résumé en JSON
python -m data_pipeline.scheduler   # collecte et stockage périodiques
pytest --cov=data_pipeline --cov=starter.api
```

## Modules

| Fichier | Rôle |
|---|---|
| `extract.py` | reprise sur erreur : 3 tentatives, délai exponentiel |
| `transform.py` | validation et normalisation (Pandas) |
| `rules.py` | seuils métier et de qualité |
| `pipeline.py` | enchaîne une collecte |
| `config.py` | variables d'environnement |
| `records.py` | lignes à stocker et KPI |
| `postgres_store.py`, `cassandra_store.py` | chargement (voir `database/README.md`) |
| `scheduler.py` | exécution périodique |

## Règles de transformation

| Donnée | Règle |
|---|---|
| `bike_id` vide | ligne rejetée |
| Coordonnées absentes ou hors de la zone (48,75–48,97 ; 2,15–2,55) | ligne rejetée |
| Doublon de `bike_id` | on garde la remontée la plus récente |
| Batterie | `current_fuel_percent` (0 à 1) × 100 ; hors bornes : valeur manquante |
| Autonomie | mètres / 1000 ; négative : valeur manquante |
| Niveau de batterie | `critical` < 20 %, `low` < 40 %, `ok`, `unknown` |
| `last_reported` | invalide ou future (> 5 min) : valeur manquante |
| Donnée périmée (`is_stale`) | sans date ou plus vieille que 24 h |
| Disponible | `is_disabled` et `is_reserved` tous deux explicitement faux |

La disponibilité est une estimation, pas une garantie de disponibilité commerciale.

## Pannes

Dott indisponible : la collecte échoue. Open-Meteo indisponible : les véhicules sont
conservés, la météo est vide et l'erreur est signalée.

L'heure d'observation météo (Europe/Paris) est convertie en UTC.
