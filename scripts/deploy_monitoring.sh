#!/usr/bin/env bash
# Déploie Prometheus et Grafana (namespace monitoring). Rejouable, droits administrateur.
set -euo pipefail
cd "$(dirname "$0")/.."

ENV_FILE="${ENV_FILE:-.env}"
kube() { kubectl --context "${KUBE_CONTEXT:-k3d-mobility}" "$@"; }

[ -f "$ENV_FILE" ] || { echo ".env manquant." >&2; exit 1; }
# Mot de passe Grafana généré au premier lancement.
if ! grep -q '^GRAFANA_ADMIN_PASSWORD=.' "$ENV_FILE"; then
  sed -i '/^GRAFANA_ADMIN_PASSWORD=$/d' "$ENV_FILE"
  printf 'GRAFANA_ADMIN_PASSWORD=%s\n' "$(head -c 18 /dev/urandom | base64 | tr '+/' '-_')" >> "$ENV_FILE"
fi

kube apply -f monitoring/namespace.yaml
grep '^GRAFANA_ADMIN_PASSWORD=' "$ENV_FILE" |
  kube -n monitoring create secret generic grafana-admin --from-env-file=/dev/stdin \
    --dry-run=client -o yaml |
  kube apply -f -
kube apply -k monitoring
for name in prometheus kube-state-metrics grafana; do
  kube -n monitoring rollout status "deployment/$name" --timeout=300s
done
echo "Grafana : http://localhost:8080/grafana (utilisateur admin)"
