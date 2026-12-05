# Real-Time Urban Mobility Intelligence

**EFREI – M2 DE2 – Intégration et déploiement continu – Projet individuel**

Plateforme de supervision d'une flotte de vélos électriques à Paris : collecte des
données publiques Dott et Open-Meteo, stockage PostgreSQL et Cassandra, API FastAPI,
dashboard Streamlit, chaîne Jenkins / SonarQube / Docker Hub, déploiement Kubernetes et
supervision Prometheus / Grafana.

> **Périmètre du déploiement** : tout tourne sur un poste local (K3s avec k3d). Le cahier
> des charges demande un VPS ou un cloud : cette exigence n'est **pas** satisfaite. Les
> manifests sont réutilisables sur un K3s distant, ce qui n'a pas été essayé.

## Architecture

Collecte toutes les 10 minutes → contrôle et transformation (Pandas) → PostgreSQL
(état courant, indicateurs, journal) et Cassandra (historique par véhicule, 3 nœuds,
RF=3) → API → dashboard. Détail et choix : [docs/architecture.md](docs/architecture.md).

## Installation complète

Prérequis : Linux, Docker (16 Go de mémoire pour tout faire tourner), `kubectl`, `k3d`,
Python 3.12.

```bash
git clone https://github.com/Xoriax/efrei-real-time-urban-mobility-starter.git
cd efrei-real-time-urban-mobility-starter
git checkout dev

python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env          # renseigner au moins POSTGRES_PASSWORD
```

Application et supervision sur Kubernetes, avec les images publiées :

```bash
k3d cluster create --config k8s/cluster.yaml
scripts/deploy_k8s.sh 8e0ea37       # ou tout autre tag publié
scripts/deploy_monitoring.sh
```

Chaîne CI/CD (SonarQube et Jenkins) : suivre [docs/pipeline.md](docs/pipeline.md).

Sans Kubernetes, pour développer : [bases avec Compose](database/README.md),
[API](backend/README.md), [dashboard](frontend/README.md), [images](docker/README.md).

## Accès

| Service | Adresse |
|---|---|
| Dashboard métier | http://localhost:8080 |
| Documentation de l'API | http://localhost:8080/docs |
| Grafana | http://localhost:8080/grafana |
| Jenkins | http://localhost:8081 |
| SonarQube | http://localhost:9000 |

Les mots de passe sont dans `.env`, jamais dans Git.

## Variables d'environnement

| Variable | Rôle | Défaut dans `.env.example` |
|---|---|---|
| `POSTGRES_HOST`, `_PORT`, `_DB`, `_USER` | connexion PostgreSQL | `localhost`, `5432`, `mobility`, `mobility` |
| `POSTGRES_PASSWORD` | secret, obligatoire | vide |
| `CASSANDRA_HOSTS`, `_PORT`, `_DC`, `_KEYSPACE` | connexion Cassandra | `localhost`, `9042`, `datacenter1`, `mobility` |
| `CASSANDRA_RF`, `CASSANDRA_CONSISTENCY` | réplication et cohérence | `1`, `ONE` (Kubernetes : `3`, `QUORUM`) |
| `COLLECT_INTERVAL_SECONDS` | intervalle de collecte (minimum 300) | `600` |
| `WEATHER_LATITUDE`, `WEATHER_LONGITUDE` | position météo | Paris |
| `API_RATE_LIMIT_PER_MINUTE` | limite de requêtes | `300` |
| `API_URL` | API appelée par le dashboard | `http://localhost:8000` |
| `SONAR_DB_PASSWORD`, `SONAR_ADMIN_PASSWORD`, `SONAR_TOKEN` | SonarQube | vides (secrets) |
| `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` | publication des images | vides (secrets) |
| `JENKINS_ADMIN_PASSWORD`, `KUBECONFIG_B64` | Jenkins, remplis par script | vides (secrets) |
| `GRAFANA_ADMIN_PASSWORD` | Grafana, rempli par script | vide (secret) |

Sur Kubernetes, les valeurs non sensibles sont dans `k8s/base/configmap.yaml`.

## Images Docker Hub

Publiées par le pipeline, avec le commit comme tag :

- [x0ria/urban-mobility-api](https://hub.docker.com/r/x0ria/urban-mobility-api/tags)
- [x0ria/urban-mobility-etl](https://hub.docker.com/r/x0ria/urban-mobility-etl/tags)
- [x0ria/urban-mobility-dashboard](https://hub.docker.com/r/x0ria/urban-mobility-dashboard/tags)

## Documentation

| Sujet | Document |
|---|---|
| Architecture, flux, choix | [docs/architecture.md](docs/architecture.md) |
| Stockage et modèle de données | [database/README.md](database/README.md) |
| API | [backend/README.md](backend/README.md) |
| Dashboard métier | [frontend/README.md](frontend/README.md) |
| Tests et qualité | [tests/README.md](tests/README.md) |
| Images Docker | [docker/README.md](docker/README.md) |
| Pipeline, credentials | [docs/pipeline.md](docs/pipeline.md) |
| Déploiement et retour arrière | [k8s/README.md](k8s/README.md) |
| Cassandra : réplication, 5 scénarios | [docs/cassandra](docs/cassandra/README.md) |
| Monitoring et alertes | [monitoring/README.md](monitoring/README.md) |
| Preuves d'exécution | [docs/preuves](docs/preuves/README.md) |

## Structure

```text
starter/         clients des API publiques (Starter Kit)
data_pipeline/   extraction, transformation, chargement, planification
database/        schémas PostgreSQL et Cassandra
backend/         API FastAPI
frontend/        dashboard Streamlit
tests/           tests automatisés
docker/          Dockerfiles, Compose applicatif et CI
k8s/             manifests Kubernetes
monitoring/      Prometheus et Grafana
scripts/         installation, qualité, images, déploiement
Jenkinsfile      pipeline CI/CD
```

## Code et services réutilisés

- **Starter Kit EFREI** : les clients `starter/api/`, `starter/main.py`,
  `data/sample.json` et `docs/architecture.png` ont été fournis. Le pipeline réutilise les
  clients. Le schéma PNG est indicatif (il montre React) ; l'architecture réalisée est
  dans `docs/architecture.md`.
- **Composants tiers** : FastAPI, Streamlit, Pandas, Plotly, Folium, psycopg,
  cassandra-driver, images officielles PostgreSQL, Cassandra, Jenkins, SonarQube,
  Prometheus, Grafana, kube-state-metrics, et l'agent
  [JMX Exporter](https://github.com/prometheus/jmx_exporter).
- **Données** : [Dott GBFS](https://gbfs.api.ridedott.com/public/v2/paris/gbfs.json),
  [Open-Meteo](https://open-meteo.com/) (CC BY 4.0), fonds de carte
  © contributeurs [OpenStreetMap](https://www.openstreetmap.org/copyright).

## Limites connues

- Déploiement local uniquement ; les 3 nœuds Cassandra partagent la même machine.
- Pas d'authentification sur l'API ni sur le dashboard, pas de TLS.
- Cassandra reçoit l'historique par véhicule mais l'API ne le relit pas : les courbes
  viennent des indicateurs agrégés de PostgreSQL.
- Le flux Dott observé ne contient qu'un type de véhicule et aucun véhicule désactivé ou
  réservé : ces filtres et indicateurs restent donc à zéro ou à une seule valeur.
- La procédure d'installation n'a pas été rejouée sur une machine vierge.
