# Résultats bruts des simulations Cassandra

Généré par `scripts/cassandra_scenarios.sh` le 04/12/2026 à 14:36 CET.
Interprétation : voir [README.md](README.md).

## Topologie et répartition des réplicas
```text
CREATE KEYSPACE consistency_test WITH replication = {'class': 'NetworkTopologyStrategy', 'datacenter1': '3'}  AND durable_writes = true;
CREATE KEYSPACE mobility WITH replication = {'class': 'NetworkTopologyStrategy', 'datacenter1': '3'}  AND durable_writes = true;
$ nodetool status consistency_test
Datacenter: datacenter1
=======================
Status=Up/Down
|/ State=Normal/Leaving/Joining/Moving
--  Address     Load        Tokens  Owns (effective)  Host ID                               Rack 
UN  10.42.0.42  108.63 KiB  16      100.0%            85ef8b18-e6d6-4a2e-a4ac-0d4d52a2c1b4  rack1
UN  10.42.0.38  108.74 KiB  16      100.0%            c79a725e-fd6f-4af3-8f01-4651112643ae  rack1
UN  10.42.0.40  80.06 KiB   16      100.0%            feb247f8-45e8-47d7-9433-d38ebf526f63  rack1
$ nodetool getendpoints consistency_test mesures s1-ONE
10.42.0.38
10.42.0.42
10.42.0.40
```

## Scénario 1 — cluster sain

État des nœuds, vu de `cassandra-0` (`nodetool status`) :
```text
--  Address     Load        Tokens  Owns (effective)  Host ID                               Rack 
UN  10.42.0.42  108.63 KiB  16      100.0%            85ef8b18-e6d6-4a2e-a4ac-0d4d52a2c1b4  rack1
UN  10.42.0.38  108.74 KiB  16      100.0%            c79a725e-fd6f-4af3-8f01-4651112643ae  rack1
UN  10.42.0.40  80.06 KiB   16      100.0%            feb247f8-45e8-47d7-9433-d38ebf526f63  rack1
```

**ONE — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY ONE; INSERT INTO consistency_test.mesures (id, valeur) VALUES ('s1-ONE', 'ecrit-ONE');

```

**ONE — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY ONE; SELECT id, valeur FROM consistency_test.mesures WHERE id = 's1-ONE';
 id     | valeur
--------+-----------
 s1-ONE | ecrit-ONE
(1 rows)
```

**QUORUM — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY QUORUM; INSERT INTO consistency_test.mesures (id, valeur) VALUES ('s1-QUORUM', 'ecrit-QUORUM');

```

**QUORUM — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY QUORUM; SELECT id, valeur FROM consistency_test.mesures WHERE id = 's1-QUORUM';
 id        | valeur
-----------+--------------
 s1-QUORUM | ecrit-QUORUM
(1 rows)
```

**ALL — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY ALL; INSERT INTO consistency_test.mesures (id, valeur) VALUES ('s1-ALL', 'ecrit-ALL');

```

**ALL — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY ALL; SELECT id, valeur FROM consistency_test.mesures WHERE id = 's1-ALL';
 id     | valeur
--------+-----------
 s1-ALL | ecrit-ALL
(1 rows)
```

## Scénario 2 — un nœud indisponible

Commande : `kubectl -n mobility scale statefulset/cassandra --replicas=2`

État des nœuds, vu de `cassandra-0` (`nodetool status`) :
```text
--  Address     Load        Tokens  Owns (effective)  Host ID                               Rack 
DN  10.42.0.42  108.63 KiB  16      100.0%            85ef8b18-e6d6-4a2e-a4ac-0d4d52a2c1b4  rack1
UN  10.42.0.38  108.74 KiB  16      100.0%            c79a725e-fd6f-4af3-8f01-4651112643ae  rack1
UN  10.42.0.40  121.08 KiB  16      100.0%            feb247f8-45e8-47d7-9433-d38ebf526f63  rack1
```

**ONE — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY ONE; INSERT INTO consistency_test.mesures (id, valeur) VALUES ('s2-ONE', 'ecrit-ONE');

```

**ONE — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY ONE; SELECT id, valeur FROM consistency_test.mesures WHERE id = 's2-ONE';
 id     | valeur
--------+-----------
 s2-ONE | ecrit-ONE
(1 rows)
```

**QUORUM — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY QUORUM; INSERT INTO consistency_test.mesures (id, valeur) VALUES ('s2-QUORUM', 'ecrit-QUORUM');

```

**QUORUM — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY QUORUM; SELECT id, valeur FROM consistency_test.mesures WHERE id = 's2-QUORUM';
 id        | valeur
-----------+--------------
 s2-QUORUM | ecrit-QUORUM
(1 rows)
```

**ALL — échec** (`cassandra-0`)
```text
cqlsh> CONSISTENCY ALL; INSERT INTO consistency_test.mesures (id, valeur) VALUES ('s2-ALL', 'ecrit-ALL');
<stdin>:1:NoHostAvailable: ('Unable to complete the operation against any hosts', {<Host: 127.0.0.1:9042 datacenter1>: Unavailable('Error from server: code=1000 [Unavailable exception] message="Cannot achieve consistency level ALL" info={\'consistency\': \'ALL
command terminated with exit code 2
```

**ALL — échec** (`cassandra-0`)
```text
cqlsh> CONSISTENCY ALL; SELECT id, valeur FROM consistency_test.mesures WHERE id = 's2-ALL';
<stdin>:1:NoHostAvailable: ('Unable to complete the operation against any hosts', {<Host: 127.0.0.1:9042 datacenter1>: Unavailable('Error from server: code=1000 [Unavailable exception] message="Cannot achieve consistency level ALL" info={\'consistency\': \'ALL
command terminated with exit code 2
```

## Scénario 3 — retour du nœud

Pendant l'absence de cassandra-2, deux écritures sont faites :

**ONE — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY ONE; INSERT INTO consistency_test.mesures (id, valeur) VALUES ('s3-ONE', 'absent-ONE');

```

**QUORUM — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY QUORUM; INSERT INTO consistency_test.mesures (id, valeur) VALUES ('s3-QUORUM', 'absent-QUORUM');

```

Commande : `kubectl -n mobility scale statefulset/cassandra --replicas=3`

État des nœuds, vu de `cassandra-0` (`nodetool status`) :
```text
--  Address     Load        Tokens  Owns (effective)  Host ID                               Rack 
UN  10.42.0.38  120.62 KiB  16      100.0%            c79a725e-fd6f-4af3-8f01-4651112643ae  rack1
UN  10.42.0.40  132.97 KiB  16      100.0%            feb247f8-45e8-47d7-9433-d38ebf526f63  rack1
UN  10.42.0.44  966.48 KiB  16      100.0%            85ef8b18-e6d6-4a2e-a4ac-0d4d52a2c1b4  rack1
```

Contrôle de convergence : cassandra-2 doit posséder les écritures manquées.

Isolement : `nodetool disablegossip` sur cassandra-0 et cassandra-1.

État des nœuds, vu de `cassandra-2` (`nodetool status`) :
```text
--  Address     Load        Tokens  Owns (effective)  Host ID                               Rack 
DN  10.42.0.38  120.62 KiB  16      100.0%            c79a725e-fd6f-4af3-8f01-4651112643ae  rack1
DN  10.42.0.40  132.97 KiB  16      100.0%            feb247f8-45e8-47d7-9433-d38ebf526f63  rack1
UN  10.42.0.44  968.64 KiB  16      100.0%            85ef8b18-e6d6-4a2e-a4ac-0d4d52a2c1b4  rack1
```

**ONE — succès** (`cassandra-2`)
```text
cqlsh> CONSISTENCY ONE; SELECT id, valeur FROM consistency_test.mesures WHERE id = 's3-ONE';
 id     | valeur
--------+------------
 s3-ONE | absent-ONE
(1 rows)
```

**ONE — succès** (`cassandra-2`)
```text
cqlsh> CONSISTENCY ONE; SELECT id, valeur FROM consistency_test.mesures WHERE id = 's3-QUORUM';
 id        | valeur
-----------+---------------
 s3-QUORUM | absent-QUORUM
(1 rows)
```

Fin d'isolement : `nodetool enablegossip` sur cassandra-0 et cassandra-1.

## Scénario 4 — deux nœuds indisponibles

Commande : `kubectl -n mobility scale statefulset/cassandra --replicas=1`

État des nœuds, vu de `cassandra-0` (`nodetool status`) :
```text
--  Address     Load        Tokens  Owns (effective)  Host ID                               Rack 
UN  10.42.0.38  120.62 KiB  16      100.0%            c79a725e-fd6f-4af3-8f01-4651112643ae  rack1
DN  10.42.0.40  132.97 KiB  16      100.0%            feb247f8-45e8-47d7-9433-d38ebf526f63  rack1
DN  10.42.0.44  968.64 KiB  16      100.0%            85ef8b18-e6d6-4a2e-a4ac-0d4d52a2c1b4  rack1
```

**ONE — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY ONE; INSERT INTO consistency_test.mesures (id, valeur) VALUES ('s4-ONE', 'ecrit-ONE');

```

**ONE — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY ONE; SELECT id, valeur FROM consistency_test.mesures WHERE id = 's4-ONE';
 id     | valeur
--------+-----------
 s4-ONE | ecrit-ONE
(1 rows)
```

**QUORUM — échec** (`cassandra-0`)
```text
cqlsh> CONSISTENCY QUORUM; INSERT INTO consistency_test.mesures (id, valeur) VALUES ('s4-QUORUM', 'ecrit-QUORUM');
<stdin>:1:NoHostAvailable: ('Unable to complete the operation against any hosts', {<Host: 127.0.0.1:9042 datacenter1>: Unavailable('Error from server: code=1000 [Unavailable exception] message="Cannot achieve consistency level QUORUM" info={\'consistency\': \'
command terminated with exit code 2
```

**QUORUM — échec** (`cassandra-0`)
```text
cqlsh> CONSISTENCY QUORUM; SELECT id, valeur FROM consistency_test.mesures WHERE id = 's4-QUORUM';
<stdin>:1:NoHostAvailable: ('Unable to complete the operation against any hosts', {<Host: 127.0.0.1:9042 datacenter1>: Unavailable('Error from server: code=1000 [Unavailable exception] message="Cannot achieve consistency level QUORUM" info={\'consistency\': \'
command terminated with exit code 2
```

**ALL — échec** (`cassandra-0`)
```text
cqlsh> CONSISTENCY ALL; INSERT INTO consistency_test.mesures (id, valeur) VALUES ('s4-ALL', 'ecrit-ALL');
<stdin>:1:NoHostAvailable: ('Unable to complete the operation against any hosts', {<Host: 127.0.0.1:9042 datacenter1>: Unavailable('Error from server: code=1000 [Unavailable exception] message="Cannot achieve consistency level ALL" info={\'consistency\': \'ALL
command terminated with exit code 2
```

**ALL — échec** (`cassandra-0`)
```text
cqlsh> CONSISTENCY ALL; SELECT id, valeur FROM consistency_test.mesures WHERE id = 's4-ALL';
<stdin>:1:NoHostAvailable: ('Unable to complete the operation against any hosts', {<Host: 127.0.0.1:9042 datacenter1>: Unavailable('Error from server: code=1000 [Unavailable exception] message="Cannot achieve consistency level ALL" info={\'consistency\': \'ALL
command terminated with exit code 2
```

## Scénario 5 — cohérence : réplica en retard

Les « hinted handoffs » sont désactivés pour empêcher le rattrapage automatique
(`nodetool disablehandoff` sur cassandra-0 et cassandra-1).

**ALL — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY ALL; INSERT INTO consistency_test.mesures (id, valeur) VALUES ('s5-lecture', 'v1');

```

**ALL — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY ALL; INSERT INTO consistency_test.mesures (id, valeur) VALUES ('s5-repair', 'v1');

```

Arrêt de cassandra-2, puis mise à jour en v2 :

**QUORUM — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY QUORUM; INSERT INTO consistency_test.mesures (id, valeur) VALUES ('s5-lecture', 'v2');

```

**QUORUM — succès** (`cassandra-0`)
```text
cqlsh> CONSISTENCY QUORUM; INSERT INTO consistency_test.mesures (id, valeur) VALUES ('s5-repair', 'v2');

```

Retour de cassandra-2 :

### 5a. Lecture ONE sur le réplica en retard

Isolement : `nodetool disablegossip` sur cassandra-0 et cassandra-1.

État des nœuds, vu de `cassandra-2` (`nodetool status`) :
```text
--  Address     Load        Tokens  Owns (effective)  Host ID                               Rack 
UN  10.42.0.47  1.03 MiB    16      100.0%            85ef8b18-e6d6-4a2e-a4ac-0d4d52a2c1b4  rack1
DN  10.42.0.38  120.65 KiB  16      100.0%            c79a725e-fd6f-4af3-8f01-4651112643ae  rack1
DN  10.42.0.45  967.33 KiB  16      100.0%            feb247f8-45e8-47d7-9433-d38ebf526f63  rack1
```

**ONE — succès** (`cassandra-2`)
```text
cqlsh> CONSISTENCY ONE; SELECT id, valeur FROM consistency_test.mesures WHERE id = 's5-lecture';
 id         | valeur
------------+--------
 s5-lecture |     v1
(1 rows)
```

**ONE — succès** (`cassandra-2`)
```text
cqlsh> CONSISTENCY ONE; SELECT id, valeur FROM consistency_test.mesures WHERE id = 's5-repair';
 id        | valeur
-----------+--------
 s5-repair |     v1
(1 rows)
```

Fin d'isolement : `nodetool enablegossip` sur cassandra-0 et cassandra-1.

### 5b. Lecture QUORUM (W=QUORUM + R=QUORUM > RF)

**QUORUM — succès** (`cassandra-2`)
```text
cqlsh> CONSISTENCY QUORUM; SELECT id, valeur FROM consistency_test.mesures WHERE id = 's5-lecture';
 id         | valeur
------------+--------
 s5-lecture |     v2
(1 rows)
```

### 5c. Réparation anti-entropie

Commande : `nodetool repair -full consistency_test` sur cassandra-2

Isolement : `nodetool disablegossip` sur cassandra-0 et cassandra-1.

État des nœuds, vu de `cassandra-2` (`nodetool status`) :
```text
--  Address     Load        Tokens  Owns (effective)  Host ID                               Rack 
UN  10.42.0.47  1.03 MiB    16      100.0%            85ef8b18-e6d6-4a2e-a4ac-0d4d52a2c1b4  rack1
DN  10.42.0.38  120.65 KiB  16      100.0%            c79a725e-fd6f-4af3-8f01-4651112643ae  rack1
DN  10.42.0.45  967.33 KiB  16      100.0%            feb247f8-45e8-47d7-9433-d38ebf526f63  rack1
```

**ONE — succès** (`cassandra-2`)
```text
cqlsh> CONSISTENCY ONE; SELECT id, valeur FROM consistency_test.mesures WHERE id = 's5-repair';
 id        | valeur
-----------+--------
 s5-repair |     v2
(1 rows)
```

**ONE — succès** (`cassandra-2`)
```text
cqlsh> CONSISTENCY ONE; SELECT id, valeur FROM consistency_test.mesures WHERE id = 's5-lecture';
 id         | valeur
------------+--------
 s5-lecture |     v2
(1 rows)
```

Fin d'isolement : `nodetool enablegossip` sur cassandra-0 et cassandra-1.

## État final

État des nœuds, vu de `cassandra-0` (`nodetool status`) :
```text
--  Address     Load        Tokens  Owns (effective)  Host ID                               Rack 
UN  10.42.0.47  1.03 MiB    16      100.0%            85ef8b18-e6d6-4a2e-a4ac-0d4d52a2c1b4  rack1
UN  10.42.0.38  136.13 KiB  16      100.0%            c79a725e-fd6f-4af3-8f01-4651112643ae  rack1
UN  10.42.0.45  967.33 KiB  16      100.0%            feb247f8-45e8-47d7-9433-d38ebf526f63  rack1
```
