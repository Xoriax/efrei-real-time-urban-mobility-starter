# Monitoring

Prometheus et Grafana surveillent le **fonctionnement technique** de la plateforme. Le
dashboard métier (Streamlit) montre les **données** : véhicules, batteries, carte. L'un
répond à « le service marche-t-il ? », l'autre à « quel est l'état de la flotte ? ».

## Déployer et accéder

```bash
scripts/deploy_k8s.sh <tag>      # l'application d'abord (inclut l'agent JMX Cassandra)
scripts/deploy_monitoring.sh     # namespace monitoring
```

- Grafana : http://localhost:8080/grafana, utilisateur `admin`, mot de passe
  `GRAFANA_ADMIN_PASSWORD` de `.env` (créé par le script). Dashboard
  « Mobility — supervision technique ».
- Prometheus (cibles et alertes) :
  `kubectl -n monitoring port-forward svc/prometheus 9090`, puis
  http://localhost:9090/alerts.

Le pipeline Jenkins ne déploie pas le monitoring : son compte n'a pas de droits sur ce
namespace.

## Sources des métriques

| Job | Source | Contenu |
|---|---|---|
| `api` | `/metrics` des 2 réplicas | requêtes, latence, erreurs, base joignable, dernière ingestion |
| `kube-state-metrics` | API Kubernetes | pods, réplicas, redémarrages, limites |
| `cadvisor` | kubelet | CPU et mémoire des conteneurs et du nœud |
| `cassandra` | agent JMX, port 7070 | disponibilité, volume, requêtes, refus, heap |

## Lire le dashboard

| Question | Panneau |
|---|---|
| Un pod est-il indisponible ? | « Pods non prêts », « Réplicas manquants » |
| Un nœud Cassandra est-il injoignable ? | « Nœuds Cassandra joignables » et sa courbe |
| Les ressources se dégradent-elles ? | CPU, mémoire par pod et du nœud, redémarrages |
| Les données arrivent-elles encore ? | « Dernière collecte réussie » (âge) |
| L'API répond-elle correctement ? | requêtes, latence p95, erreurs 4xx et 5xx |

## Alertes

Définies dans [alerts.yml](alerts.yml). Elles sont visibles dans Prometheus et dans le
panneau « Alertes actives ». Aucune notification n'est envoyée (pas d'Alertmanager).

| Alerte | Condition |
|---|---|
| `PodIndisponible` | réplicas prêts inférieurs aux réplicas voulus, 1 min |
| `NoeudCassandraInjoignable` | nœud qui ne répond pas, 1 min |
| `BaseIndisponible`, `ApiIndisponible` | PostgreSQL ou API injoignable, 1 min |
| `IngestionEnRetard` | aucune collecte réussie depuis 30 min |
| `MemoireProcheLimite` | plus de 90 % de la limite mémoire, 5 min |
| `ErreursApi`, `ApiLente` | plus de 5 % de 5xx ; p95 supérieur à 1 s |

## Reproduire les pannes (environnement de test)

**Nœud Cassandra arrêté** — observé : `NoeudCassandraInjoignable` pour `cassandra-2`.

```bash
kubectl -n mobility scale statefulset/cassandra --replicas=2
# après 2 minutes : constater, puis
kubectl -n mobility scale statefulset/cassandra --replicas=3
```

`PodIndisponible` ne se déclenche pas ici : Kubernetes n'attend plus que 2 réplicas.

**Pod indisponible** — observé : `cassandra-2` reste `Pending`, `PodIndisponible` et
`NoeudCassandraInjoignable` se déclenchent.

```bash
kubectl cordon k3d-mobility-server-0       # plus aucun nouveau pod
kubectl -n mobility delete pod cassandra-2
# après 2 minutes : constater, puis
kubectl uncordon k3d-mobility-server-0
```

Les alertes de ressources, d'API, de base et d'ingestion n'ont pas été provoquées.

## Limites

- Prometheus et Grafana tournent sur la même machine que ce qu'ils surveillent.
- L'agent JMX est téléchargé au démarrage de chaque pod Cassandra (somme vérifiée) : un
  accès à GitHub est nécessaire.
- Historique conservé 7 jours.
- Après un redémarrage, des séries de l'ancien pod restent visibles quelques minutes.
