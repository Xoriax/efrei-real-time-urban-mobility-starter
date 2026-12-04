# Backend – FastAPI

```bash
uvicorn backend.main:create --factory --port 8000
```

Documentation interactive : http://localhost:8000/docs. Les bases et le pipeline doivent
avoir été lancés (voir `database/README.md`).

## Endpoints

| Endpoint | Rôle |
|---|---|
| `GET /api/health` | API et PostgreSQL (503 si la base est injoignable) |
| `GET /api/health/live` | processus vivant, sans dépendance |
| `GET /api/vehicles` | véhicules courants, filtrés et paginés |
| `GET /api/vehicles/{bike_id}` | fiche d'un véhicule |
| `GET /api/vehicle-types` | types présents |
| `GET /api/kpis` | indicateurs de la dernière collecte |
| `GET /api/history?from=&to=` | évolution des indicateurs (24 h par défaut, 31 jours max) |
| `GET /api/weather` | dernière météo |
| `GET /api/ingestion/latest` | date et résultat de la dernière collecte |
| `GET /metrics` | métriques Prometheus |

Filtres de `/api/vehicles` : `battery_below` (strictement inférieur), `battery_min`,
`min_range_km`, `max_range_km`, `available`, `vehicle_type`, `limit` (500 par défaut,
10 000 max), `offset`. Exemple : `/api/vehicles?battery_below=20`.

L'historique vient des agrégats PostgreSQL (`snapshot_kpis`) ; l'API ne lit pas Cassandra.

## Réponses

```json
{"success": true, "data": [], "error": null, "meta": {"total": 0, "limit": 500, "offset": 0}}
```

Erreurs : 404 (donnée absente), 422 (paramètre invalide), 429 (débit dépassé),
503 (base indisponible), 500. Aucun détail interne n'est renvoyé.

## Sécurité

- Requêtes SQL paramétrées.
- Débit limité par adresse (`API_RATE_LIMIT_PER_MINUTE`, 300 par défaut), compté par instance.
- Pas d'authentification : données publiques en lecture seule. `/metrics` ne doit pas être
  exposé hors du réseau interne.

## Tests

```bash
pytest                      # sans base de données
RUN_INTEGRATION=1 pytest    # avec PostgreSQL démarré, dans un schéma jetable
```
