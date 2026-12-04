# Kubernetes (K3s)

Cluster K3s local avec k3d. **Limite assumée** : le cahier des charges demande un VPS ou
un cloud ; ce déploiement est local. Les manifests sont réutilisables sur un K3s distant.

## Prérequis

Docker (16 Go de mémoire conseillés), `kubectl` et `k3d` (testé : 1.37.3 et 5.9.0).

## Déployer

```bash
k3d cluster create --config k8s/cluster.yaml
scripts/deploy_k8s.sh <tag-image>        # tag publié sur Docker Hub, ex. 625315d
```

Application : http://localhost:8080 · API : http://localhost:8080/docs

Le script crée le Secret `mobility-secrets` à partir de `POSTGRES_PASSWORD` du fichier
`.env`, applique `k8s/base/`, attend les déploiements et interroge `/api/health`.
Sur un autre cluster : `KUBE_CONTEXT=... APP_URL=... scripts/deploy_k8s.sh <tag>`.

## Composants

| Ressource | Rôle | Réplicas | Sondes |
|---|---|---|---|
| Deployment `api` | FastAPI | 2 | prêt : base joignable ; vivant : processus |
| Deployment `etl` | collecte | 1 (`Recreate`) | âge de la dernière collecte |
| Deployment `dashboard` | Streamlit | 1 | `/_stcore/health` |
| StatefulSet `postgres` | base, PVC 5 Gi | 1 | `pg_isready` |
| StatefulSet `cassandra` | historique, PVC 2 Gi par pod | 3 | prêt : nœud `UN` ; vivant : port 7000 |
| Ingress `mobility` | `/` dashboard, `/api` et `/docs` API | | |

ConfigMap `mobility-config` pour les valeurs non sensibles. Chaque conteneur a des
ressources demandées et limitées, tourne sans root et sans capacités. `restartPolicy`
vaut `Always` (valeur par défaut des Deployments et StatefulSets).

## Vérifier

```bash
kubectl -n mobility get pods,services,pvc,ingress
kubectl -n mobility logs deploy/etl -c etl
curl http://localhost:8080/api/ingestion/latest
```

## Mettre à jour et revenir en arrière

```bash
scripts/deploy_k8s.sh <nouveau-tag>                  # mise à jour progressive

kubectl -n mobility rollout history deployment/api
kubectl -n mobility rollout undo deployment/api      # version précédente
```

Après un `rollout undo`, relancer `scripts/deploy_k8s.sh` avec le bon tag pour réaligner
l'état appliqué. Le retour arrière ne touche ni aux données ni au schéma.

## Arrêter

`k3d cluster stop mobility` (données conservées) ; `k3d cluster delete mobility` les
supprime.

## Cassandra

Trois nœuds, keyspace en `NetworkTopologyStrategy` avec RF=3, écritures en `QUORUM`.
Les pods démarrent un par un : le premier déploiement prend plusieurs minutes.

```bash
kubectl -n mobility exec cassandra-0 -- nodetool status
```

Configuration et résultats des 5 scénarios : [docs/cassandra](../docs/cassandra/README.md).

## Monitoring

Prometheus et Grafana : voir [monitoring](../monitoring/README.md).
