# Tests et qualité logicielle

## Lancer les tests

```bash
pytest                                  # tests rapides, sans base de données
RUN_INTEGRATION=1 pytest                # ajoute les tests sur PostgreSQL démarré
pytest --cov --cov-report=term-missing  # avec la couverture
```

| Fichiers | Couvre |
|---|---|
| `test_dott_api.py`, `test_weather_api.py`, `test_starter.py` | clients API et erreurs |
| `test_transform.py`, `test_records.py` | règles ETL et métier |
| `test_pipeline.py`, `test_scheduler.py`, `test_stores.py` | collecte, pannes, chargement |
| `test_api.py`, `test_rate_limit.py` | endpoints FastAPI |
| `test_integration_postgres.py` | SQL réel, dans un schéma jetable |
| `test_dashboard_logic.py`, `test_dashboard_app.py` | dashboard Streamlit |

Les appels réseau sont simulés. Cassandra n'a pas de test automatique sur un vrai nœud.

## SonarQube en local

```bash
# Dans .env : SONAR_DB_PASSWORD et SONAR_ADMIN_PASSWORD
# (admin : 12 caractères au moins, majuscule, minuscule, chiffre et caractère spécial)
docker compose --env-file .env -f docker/compose.ci.yml up -d
python scripts/sonar_setup.py            # attendre que http://localhost:9000 réponde
RUN_INTEGRATION=1 scripts/quality.sh     # tests, couverture, analyse, Quality Gate
```

Interface : http://localhost:9000 (utilisateur `admin`).
`quality.sh` retourne un code d'erreur si le Quality Gate échoue.

## Quality Gate « mobility »

| Condition, sur tout le code | Le portail échoue si |
|---|---|
| Couverture | < 80 % |
| Lignes dupliquées | > 2,9 % (exigence : strictement moins de 3 %) |
| Anomalies bloquantes | > 0 |
| Note de fiabilité et note de sécurité | moins bonne que A |

SonarQube peut ajouter à tout nouveau portail des conditions sur le nouveau code ;
elles sont conservées.

## Périmètre de la couverture

- **Analysé** : `starter/`, `data_pipeline/`, `backend/`, `frontend/`, sans exclusion.
- **Hors périmètre** : `scripts/` (installation et lancement de SonarQube),
  `database/` (schémas), `docker/`, documentation. `tests/` est déclaré comme tests.

## Pipeline

Jenkins rejoue ces tests et le Quality Gate à chaque push : voir [le pipeline](../docs/pipeline.md).
