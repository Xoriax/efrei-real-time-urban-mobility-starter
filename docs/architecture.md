# Architecture

## Vue d'ensemble

```mermaid
flowchart LR
    dott[Dott GBFS] --> etl
    meteo[Open-Meteo] --> etl
    subgraph k8s["Kubernetes (K3s) - namespace mobility"]
        etl[ETL Python / Pandas]
        pg[(PostgreSQL)]
        cass[(Cassandra x3, RF=3)]
        api[API FastAPI x2]
        ui[Dashboard Streamlit]
        etl --> pg
        etl --> cass
        pg --> api
        api --> ui
    end
    user([Utilisateur]) -->|Ingress| ui
    user -->|/api, /docs| api
    subgraph mon["namespace monitoring"]
        prom[Prometheus] --> graf[Grafana]
    end
    api -. métriques .-> prom
    cass -. agent JMX .-> prom
```

```mermaid
flowchart LR
    push[Push sur dev] --> jenkins[Jenkins]
    jenkins --> tests[Tests + couverture] --> sonar[SonarQube] --> gate{Quality Gate}
    gate -->|rouge| stop[Arrêt]
    gate -->|vert| build[Images] --> hub[Docker Hub] --> deploy[Déploiement] --> check[Vérification]
```

## Flux de données

1. **Extraction** : flux Dott (découverte puis véhicules) et météo, avec nouvelles
   tentatives en cas d'échec.
2. **Contrôle et transformation** : identifiant présent, coordonnées dans la zone de
   Paris, doublons, valeurs nulles. Les lignes rejetées sont comptées par motif.
3. **Chargement** : PostgreSQL remplace la flotte courante dans une transaction et ajoute
   les indicateurs ; Cassandra ajoute un enregistrement par véhicule.
4. **Exposition** : l'API lit PostgreSQL ; le dashboard ne lit que l'API.

## Règles métier

| Règle | Définition |
|---|---|
| Disponible | ni désactivé ni réservé (règle simplifiée, sans garantie commerciale) |
| Batterie critique | inférieure à 20 % |
| Batterie faible | de 20 % à moins de 40 % |
| Batterie correcte | 40 % et plus |
| Autonomie | mètres convertis en kilomètres |

## Choix techniques

| Choix | Raison |
|---|---|
| Streamlit | une seule chaîne Python pour les tests et la couverture |
| PostgreSQL pour l'état courant et les agrégats | requêtes filtrées et paginées |
| Cassandra pour l'historique détaillé | ajouts massifs, expiration à 7 jours, réplication |
| Partition `(jour, bucket)` | borne la taille des partitions |
| `QUORUM`, RF=3 | tolère la perte d'un nœud |
| Collecte toutes les 10 minutes | environ 5 000 véhicules par collecte : volume maîtrisé |
| K3s avec k3d | pas de VPS ; manifests Kubernetes standard |
| `pollSCM` | Jenkins local, non joignable par GitHub |

## Pannes prises en compte

| Panne | Comportement |
|---|---|
| Source Dott indisponible | nouvelles tentatives, collecte `failed`, données précédentes conservées |
| Météo ou une base en échec | collecte `partial`, journalisée dans `ingestion_runs` |
| Flux vide | la flotte courante n'est pas écrasée |
| Un nœud Cassandra arrêté | écritures en `QUORUM` toujours acceptées |
| PostgreSQL injoignable | `/api/health` répond 503, l'API n'est plus « prête » |

PostgreSQL n'a qu'une instance : sa panne rend le service indisponible. Il n'y a pas de
sauvegarde automatisée.
