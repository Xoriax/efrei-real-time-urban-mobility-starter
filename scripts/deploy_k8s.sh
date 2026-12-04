#!/usr/bin/env bash
# Déploie les images publiées d'un tag donné : scripts/deploy_k8s.sh <tag>
set -euo pipefail
cd "$(dirname "$0")/.."

TAG="${1:?Usage : scripts/deploy_k8s.sh <tag-image>}"
[[ "$TAG" =~ ^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$ ]] || { echo "Tag invalide." >&2; exit 1; }
ENV_FILE="${ENV_FILE:-.env}"
# Contexte explicite : ne jamais déployer par erreur sur un autre cluster.
kube() { kubectl --context "${KUBE_CONTEXT:-k3d-mobility}" "$@"; }

# SKIP_BOOTSTRAP=1 (Jenkins) : le namespace et le Secret existent déjà, et le compte
# de déploiement n'a pas accès aux Secrets.
if [ "${SKIP_BOOTSTRAP:-}" != 1 ]; then
  grep -q '^POSTGRES_PASSWORD=.' "$ENV_FILE" || { echo "POSTGRES_PASSWORD manquant." >&2; exit 1; }
  kube apply -f k8s/base/namespace.yaml
  # Le secret passe par l'entrée standard : ni dans Git, ni dans les arguments.
  grep '^POSTGRES_PASSWORD=' "$ENV_FILE" |
    kube -n mobility create secret generic mobility-secrets --from-env-file=/dev/stdin \
      --dry-run=client -o yaml |
    kube apply -f -
fi

kube kustomize k8s/base | sed "s/:IMAGE_TAG$/:$TAG/" | kube apply -f -

kube -n mobility rollout status statefulset/postgres --timeout=300s
kube -n mobility rollout status statefulset/cassandra --timeout=900s
for name in api etl dashboard; do
  kube -n mobility rollout status "deployment/$name" --timeout=300s
done
kube -n mobility get pods,services,pvc,ingress
curl -fsS --retry 20 --retry-delay 3 --retry-all-errors "${APP_URL:-http://localhost:8080}/api/health"
echo
