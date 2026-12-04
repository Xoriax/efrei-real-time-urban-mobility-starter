# Cassandra : configuration et tests de cohérence

Sorties complètes (commandes, état des nœuds, réponses) : [results.md](results.md).

## Configuration

| Élément | Valeur |
|---|---|
| Manifeste | `k8s/base/cassandra.yaml` : StatefulSet de 3 pods, service headless, un PVC par pod |
| Version | Cassandra 5.0.9 |
| Topologie | 1 datacenter (`datacenter1`), 1 rack, 3 nœuds |
| Réplication | `NetworkTopologyStrategy`, `datacenter1: 3` |
| Cohérence de l'application | `QUORUM` (ConfigMap `CASSANDRA_CONSISTENCY`) |

Avec RF=3 sur 3 nœuds, chaque nœud possède une copie de chaque ligne :
`nodetool status` indique 100 % et `nodetool getendpoints` renvoie les trois adresses.

## Réplication et niveau de cohérence

- Le **facteur de réplication** (RF) est le nombre de copies. Il est défini par keyspace.
- Le **niveau de cohérence** (CL) est le nombre de copies qui doivent répondre pour
  qu'une requête réussisse. Il est choisi à chaque requête.

Avec RF=3 : `ONE` = 1 réplica, `QUORUM` = 2, `ALL` = 3. Changer le CL ne change pas le
nombre de copies : une écriture `ONE` est quand même envoyée aux trois réplicas.

## Rejouer les tests

```bash
scripts/cassandra_scenarios.sh      # environ 15 minutes, cluster de test uniquement
```

Le script suspend la collecte, travaille dans le keyspace `consistency_test`, puis remet
les 3 nœuds et la collecte en place. Il remplace `results.md`.

## Résultats observés

Chaque case a été testée en écriture et en lecture, sur des clés propres au scénario.

| Nœuds disponibles | ONE | QUORUM | ALL |
|---|---|---|---|
| 3 (scénario 1) | succès | succès | succès |
| 2 (scénario 2) | succès | succès | échec (`Unavailable`) |
| 1 (scénario 4) | succès | échec (`Unavailable`) | échec (`Unavailable`) |

### Scénario 1 — cluster sain

Les trois nœuds sont `UN` et les trois niveaux réussissent.

### Scénario 2 — un nœud indisponible

`cassandra-2` est `DN`. `ONE` et `QUORUM` réussissent car 2 réplicas répondent. `ALL`
échoue : le coordinateur sait qu'il manque un réplica et refuse la requête. Le service
reste utilisable en `QUORUM`.

### Scénario 3 — retour du nœud

Deux lignes sont écrites (`ONE` et `QUORUM`) pendant l'absence de `cassandra-2`. Après
son retour, les trois nœuds sont `UN`.

Pour vérifier ce que le nœud possède **réellement**, on coupe le gossip des deux autres
(`nodetool disablegossip`) puis on lit en `ONE` sur `cassandra-2` : il ne peut répondre
qu'avec sa propre copie. Les deux lignes sont présentes. Aucune lecture ni réparation
n'avait été lancée sur ces clés : nous attribuons le rattrapage aux **hinted handoffs**,
des écritures mises de côté par les autres nœuds puis rejouées au retour.

Ce mécanisme n'est pas une garantie : les hints ne sont conservés qu'un temps limité
(3 heures par défaut). Après une absence plus longue, il faut lancer `nodetool repair`.

### Scénario 4 — deux nœuds indisponibles

Seul `cassandra-0` est `UN`. `ONE` réussit, `QUORUM` et `ALL` échouent. L'application,
configurée en `QUORUM`, ne pourrait donc plus écrire son historique dans cet état (non
testé avec l'application, la collecte étant suspendue pendant les scénarios).

### Scénario 5 — cohérence après écriture

Les hinted handoffs sont désactivés pour fabriquer un réplica en retard : `v1` est
écrit en `ALL`, `cassandra-2` est arrêté, `v2` est écrit en `QUORUM`, puis le nœud revient.

| Étape | Lecture | Valeur lue |
|---|---|---|
| 5a. réplica en retard, isolé | `ONE` sur `cassandra-2` | `v1` (périmée), pour les 2 clés |
| 5b. cluster complet | `QUORUM` sur la clé `s5-lecture` | `v2` |
| 5c. après `nodetool repair -full`, nœud isolé | `ONE` sur `cassandra-2` | `v2`, pour les 2 clés |

- **5a** : une lecture réussie n'est pas forcément à jour. Un nœud revenu `UN` peut
  encore contenir d'anciennes valeurs.
- **5b** : écriture `QUORUM` (2) + lecture `QUORUM` (2) > RF (3). Au moins un réplica
  interrogé possède la dernière écriture, et la valeur la plus récente (horodatage)
  l'emporte.
- **5c** : la réparation compare les réplicas et recopie les données manquantes. La clé
  `s5-repair`, jamais lue en `QUORUM`, montre son effet : `v1` avant, `v2` après. Pour
  `s5-lecture`, le test ne sépare pas l'effet de la réparation de celui du *read repair*
  que la lecture 5b a pu déclencher.

## Choix pour l'application

L'application écrit en `QUORUM`, ce qui supporte la perte d'un nœud. Associé à des
lectures `QUORUM`, cela donne des lectures à jour. `ALL` serait bloqué par une seule
panne. `ONE` resterait disponible avec un seul nœud, au risque de lire des valeurs
anciennes.

Le niveau de cohérence ne remplace pas une stratégie applicative :

- Cassandra résout un conflit par **la dernière écriture** (horodatage), sans fusion.
  L'historique des véhicules est ajouté avec une clé contenant l'heure de collecte, sans
  mise à jour concurrente d'une même ligne.
- PostgreSQL et Cassandra n'ont pas de transaction commune. Une écriture en échec donne
  une collecte `partial`, qui n'est pas rejouée.
- Une écriture en délai dépassé peut avoir été appliquée sur certains réplicas :
  Cassandra ne l'annule pas.

## Limites

- Les 3 nœuds tournent sur **la même machine** : la réplication entre nœuds est
  démontrée, pas la tolérance à la panne d'un serveur ou d'un disque.
- Un seul rack et un seul datacenter.
- Authentification et chiffrement Cassandra non activés ; le service n'est pas exposé
  hors du cluster.
