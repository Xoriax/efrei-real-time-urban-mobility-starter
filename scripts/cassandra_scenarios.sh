#!/usr/bin/env bash
# Rejoue les 5 scénarios de cohérence sur le cluster et consigne les résultats bruts
# dans docs/cassandra/results.md. Environ 15 minutes. ENVIRONNEMENT DE TEST UNIQUEMENT :
# des nœuds Cassandra sont arrêtés et la collecte est suspendue.
set -euo pipefail
cd "$(dirname "$0")/.."

CONTEXT="${KUBE_CONTEXT:-k3d-mobility}"
KS=consistency_test
OUT=docs/cassandra/results.md
LEVELS="ONE QUORUM ALL"

kube() { kubectl --context "$CONTEXT" -n mobility "$@"; }
node() { local pod=$1; shift; kube exec "$pod" -c cassandra -- "$@"; }
cql() { node "$1" env CQL_HISTORY=/dev/null HOME=/tmp cqlsh --request-timeout=30 -e "$2" 2>&1; }
log() { printf '%s\n' "$*" >> "$OUT"; echo "$*" >&2; }

count_state() { node "$1" nodetool status 2>/dev/null | grep -c "^$2 " || true; }

# wait_ring <pod observateur> <nombre UN> <nombre DN>
wait_ring() {
  for _ in $(seq 1 90); do
    [ "$(count_state "$1" UN)" = "$2" ] && [ "$(count_state "$1" DN)" = "$3" ] && return 0
    sleep 5
  done
  echo "L'anneau n'a pas atteint $2 UN / $3 DN vu de $1." >&2
  return 1
}

scale() {
  kube scale statefulset/cassandra --replicas="$1" >/dev/null
  if [ "$1" = 3 ]; then
    kube rollout status statefulset/cassandra --timeout=900s >/dev/null
  else
    for i in $(seq "$1" 2); do kube wait --for=delete "pod/cassandra-$i" --timeout=300s >/dev/null; done
  fi
  wait_ring cassandra-0 "$1" "$((3 - $1))"
}

state() {
  log ""
  log "État des nœuds, vu de \`$1\` (\`nodetool status\`) :"
  log '```text'
  log "$(node "$1" nodetool status | grep -E '^(--|[UD][NLJM])')"
  log '```'
}

# run <pod> <niveau> <requête> : exécute et consigne la commande et sa sortie.
run() {
  local pod=$1 level=$2 query=$3 output status="succès"
  output=$(cql "$pod" "CONSISTENCY $level; $query") || status="échec"
  log ""
  log "**$level — $status** (\`$pod\`)"
  log '```text'
  log "cqlsh> CONSISTENCY $level; $query"
  log "$(printf '%s\n' "$output" | grep -vE '^(Consistency level set|Warning:|$)' | cut -c1-260)"
  log '```'
}

write() { run "$1" "$2" "INSERT INTO $KS.mesures (id, valeur) VALUES ('$3', '$4');"; }
read_row() { run "$1" "$2" "SELECT id, valeur FROM $KS.mesures WHERE id = '$3';"; }

all_levels() {  # <préfixe de clé>
  for level in $LEVELS; do
    write cassandra-0 "$level" "$1-$level" "ecrit-$level"
    read_row cassandra-0 "$level" "$1-$level"
  done
}

# Coupe le gossip de cassandra-0 et 1 : cassandra-2 ne peut répondre qu'avec sa copie.
isolate_node2() {
  log ""
  log "Isolement : \`nodetool disablegossip\` sur cassandra-0 et cassandra-1."
  node cassandra-0 nodetool disablegossip
  node cassandra-1 nodetool disablegossip
  wait_ring cassandra-2 1 2
  state cassandra-2
}

rejoin() {
  log ""
  log "Fin d'isolement : \`nodetool enablegossip\` sur cassandra-0 et cassandra-1."
  node cassandra-0 nodetool enablegossip
  node cassandra-1 nodetool enablegossip
  wait_ring cassandra-2 3 0
  wait_ring cassandra-0 3 0
}

restore() {
  echo "Remise en état du cluster..." >&2
  kube scale statefulset/cassandra --replicas=3 >/dev/null || true
  kube rollout status statefulset/cassandra --timeout=900s >/dev/null || true
  for i in 0 1; do node "cassandra-$i" sh -c 'nodetool enablegossip; nodetool enablehandoff' || true; done
  kube scale deployment/etl --replicas=1 >/dev/null || true
}
trap restore EXIT

kube scale deployment/etl --replicas=0 >/dev/null
scale 3
cql cassandra-0 "DROP KEYSPACE IF EXISTS $KS;" >/dev/null
cql cassandra-0 "CREATE KEYSPACE $KS WITH replication = {'class': 'NetworkTopologyStrategy', 'datacenter1': 3};" >/dev/null
cql cassandra-0 "CREATE TABLE $KS.mesures (id text PRIMARY KEY, valeur text);" >/dev/null

: > "$OUT"
log "# Résultats bruts des simulations Cassandra"
log ""
log "Généré par \`scripts/cassandra_scenarios.sh\` le $(date '+%d/%m/%Y à %H:%M %Z')."
log "Interprétation : voir [README.md](README.md)."
log ""
log "## Topologie et répartition des réplicas"
log '```text'
log "$(cql cassandra-0 "DESCRIBE KEYSPACE $KS;" | grep 'CREATE KEYSPACE')"
log "$(cql cassandra-0 "DESCRIBE KEYSPACE mobility;" | grep 'CREATE KEYSPACE')"
log '$ nodetool status consistency_test'
log "$(node cassandra-0 nodetool status $KS)"
log "\$ nodetool getendpoints $KS mesures s1-ONE"
log "$(node cassandra-0 nodetool getendpoints $KS mesures s1-ONE)"
log '```'

log ""
log "## Scénario 1 — cluster sain"
state cassandra-0
all_levels s1

log ""
log "## Scénario 2 — un nœud indisponible"
log ""
log "Commande : \`kubectl -n mobility scale statefulset/cassandra --replicas=2\`"
scale 2
state cassandra-0
all_levels s2

log ""
log "## Scénario 3 — retour du nœud"
log ""
log "Pendant l'absence de cassandra-2, deux écritures sont faites :"
write cassandra-0 ONE s3-ONE absent-ONE
write cassandra-0 QUORUM s3-QUORUM absent-QUORUM
log ""
log "Commande : \`kubectl -n mobility scale statefulset/cassandra --replicas=3\`"
scale 3
state cassandra-0
sleep 45
log ""
log "Contrôle de convergence : cassandra-2 doit posséder les écritures manquées."
isolate_node2
read_row cassandra-2 ONE s3-ONE
read_row cassandra-2 ONE s3-QUORUM
rejoin

log ""
log "## Scénario 4 — deux nœuds indisponibles"
log ""
log "Commande : \`kubectl -n mobility scale statefulset/cassandra --replicas=1\`"
scale 1
state cassandra-0
all_levels s4
scale 3

log ""
log "## Scénario 5 — cohérence : réplica en retard"
log ""
log "Les « hinted handoffs » sont désactivés pour empêcher le rattrapage automatique"
log "(\`nodetool disablehandoff\` sur cassandra-0 et cassandra-1)."
for i in 0 1; do node "cassandra-$i" sh -c 'nodetool disablehandoff; nodetool truncatehints'; done
for key in s5-lecture s5-repair; do write cassandra-0 ALL "$key" v1; done
log ""
log "Arrêt de cassandra-2, puis mise à jour en v2 :"
scale 2
for key in s5-lecture s5-repair; do write cassandra-0 QUORUM "$key" v2; done
log ""
log "Retour de cassandra-2 :"
scale 3
log ""
log "### 5a. Lecture ONE sur le réplica en retard"
isolate_node2
read_row cassandra-2 ONE s5-lecture
read_row cassandra-2 ONE s5-repair
rejoin
log ""
log "### 5b. Lecture QUORUM (W=QUORUM + R=QUORUM > RF)"
read_row cassandra-2 QUORUM s5-lecture
log ""
log "### 5c. Réparation anti-entropie"
log ""
log "Commande : \`nodetool repair -full $KS\` sur cassandra-2"
node cassandra-2 nodetool repair -full "$KS" >/dev/null
isolate_node2
read_row cassandra-2 ONE s5-repair
read_row cassandra-2 ONE s5-lecture
rejoin

log ""
log "## État final"
state cassandra-0
