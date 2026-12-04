# Stockage des données

## Démarrage

```bash
cp .env.example .env      # puis renseigner POSTGRES_PASSWORD
docker compose --env-file .env -f docker/compose.yml up -d --wait
python -m data_pipeline.scheduler   # une collecte toutes les 10 minutes
```

`docker compose ... down` arrête les bases en conservant les données.

## Rôle de chaque base

| Base | Contenu | Écriture |
|---|---|---|
| PostgreSQL | flotte courante, KPI par collecte, météo, journal des collectes | remplacement transactionnel de la flotte, ajout pour le reste |
| Cassandra | un enregistrement par véhicule et par collecte | ajout, expiration après 7 jours |

La flotte courante est remplacée entièrement : un véhicule absent du flux ne doit plus
être compté. Un flux vide ne remplace rien.

## Modèle Cassandra

Table `vehicle_snapshots`, clé primaire `((day, bucket), snapshot_ts, bike_id)`.

- `(day, bucket)` : clé de partition. `bucket` (0 à 15) est dérivé de `bike_id` et borne
  la taille des partitions, soit environ 45 000 lignes avec 5 000 véhicules.
- `snapshot_ts`, `bike_id` : clés de clustering, les plus récents d'abord.
- Lire une journée demande d'interroger les 16 buckets.

Le facteur de réplication (`CASSANDRA_RF`) et le niveau de cohérence
(`CASSANDRA_CONSISTENCY`) sont configurables. Avec Compose : un nœud, RF=1. Sur Kubernetes : 3 nœuds,
RF=3 ([détails](../docs/cassandra/README.md)). Le RF d'un
keyspace déjà créé ne change pas avec la variable : il faut un `ALTER KEYSPACE`.

## Synchronisation

Il n'y a pas de transaction commune aux deux bases. Le pipeline les charge
indépendamment et note le résultat dans `ingestion_runs` :
`success`, `partial` (une base ou la météo en échec) ou `failed`.
Une collecte manquée dans une base n'est pas rejouée.
