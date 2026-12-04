#!/usr/bin/env bash
# Prépare les secrets de Jenkins dans .env (rejouable). Aucun secret n'est affiché.
#   - crée le compte Kubernetes de déploiement et son kubeconfig ;
#   - génère le mot de passe administrateur de Jenkins s'il manque.
set -euo pipefail
cd "$(dirname "$0")/.."

ENV_FILE=.env
[ -f "$ENV_FILE" ] || { echo ".env manquant." >&2; exit 1; }
admin() { kubectl --context "${KUBE_CONTEXT:-k3d-mobility}" "$@"; }

# Remplace ou ajoute CLE=valeur, la valeur étant lue sur l'entrée standard.
set_env() {
  local key=$1 value tmp
  value=$(cat)
  tmp=$(mktemp)
  grep -v "^$key=" "$ENV_FILE" > "$tmp" || true
  printf '%s=%s\n' "$key" "$value" >> "$tmp"
  cat "$tmp" > "$ENV_FILE"
  rm -f "$tmp"
}

admin apply -f k8s/base/namespace.yaml
admin apply -f k8s/ci/rbac.yaml

secret() { admin -n mobility get secret jenkins-deployer-token -o "jsonpath={.data.$1}"; }
for _ in $(seq 1 30); do [ -n "$(secret token)" ] && break; sleep 1; done

# Adresse du cluster vue depuis le réseau Docker k3d-mobility.
base64 -w0 <<EOF | set_env KUBECONFIG_B64
apiVersion: v1
kind: Config
clusters:
- name: k3d-mobility
  cluster:
    server: https://k3d-mobility-serverlb:6443
    certificate-authority-data: $(secret 'ca\.crt')
users:
- name: jenkins-deployer
  user:
    token: $(secret token | base64 -d)
contexts:
- name: k3d-mobility
  context: {cluster: k3d-mobility, user: jenkins-deployer, namespace: mobility}
current-context: k3d-mobility
EOF

grep -q '^JENKINS_ADMIN_PASSWORD=.' "$ENV_FILE" ||
  head -c 18 /dev/urandom | base64 | tr '+/' '-_' | set_env JENKINS_ADMIN_PASSWORD

for key in DOCKERHUB_USERNAME DOCKERHUB_TOKEN SONAR_TOKEN; do
  grep -q "^$key=." "$ENV_FILE" || echo "À renseigner dans .env : $key"
done
echo "Préparation terminée."
