# Preuves d'exécution

Relevés des 4 et 5 décembre 2026, sur le cluster local.

| Fichier | Montre |
|---|---|
| [jenkins-build-2-reussi.txt](jenkins-build-2-reussi.txt) | pipeline complet réussi, déclenché par un push (« Started by an SCM change ») |
| [jenkins-build-4-quality-gate.txt](jenkins-build-4-quality-gate.txt) | Quality Gate rouge : construction, publication et déploiement ignorés |
| [sonarqube-et-dockerhub.txt](sonarqube-et-dockerhub.txt) | conditions du Quality Gate, mesures et tags publiés |
| [kubernetes.txt](kubernetes.txt) | workloads, anneau Cassandra, historique des déploiements, endpoints |
| [grafana-normal.png](grafana-normal.png) | supervision à l'état normal |
| [grafana-noeud-arrete.png](grafana-noeud-arrete.png) | un nœud Cassandra arrêté et son alerte |
| [grafana-cassandra.png](grafana-cassandra.png) | panneaux Cassandra |
| [jenkins-stage-view.png](jenkins-stage-view.png) | étapes des builds 1 à 4, dont le blocage du build 4 |
| [sonarqube.png](sonarqube.png) | Quality Gate réussi (nouveau code) |
| [sonarqube-couverture.png](sonarqube-couverture.png) | code complet : couverture 96,5 %, duplication 0 %, aucune anomalie ouverte |
| [sonarqube-historique.png](sonarqube-historique.png) | analyses successives, dont l'échec provoqué |
| [dockerhub.png](dockerhub.png) | tags publiés de l'image API |
| [kubernetes.png](kubernetes.png) | pods, workloads et 3 nœuds Cassandra |
| [dashboard-vue.png](dashboard-vue.png) | indicateurs, carte et date de dernière ingestion |
| [dashboard-batterie-faible.png](dashboard-batterie-faible.png) | filtre « batterie < 20 % » |
| [dashboard-fiche.png](dashboard-fiche.png) | fiche d'un véhicule |
| [dashboard-repartitions.png](dashboard-repartitions.png) | répartitions de la flotte |
| [dashboard-evolutions.png](dashboard-evolutions.png) | évolution des indicateurs |

Le build 4 a été provoqué en relevant temporairement le seuil de couverture à 99 %
(couverture réelle : 96,5 %), puis le seuil a été remis à 80 %.

L'analyse du relevé SonarQube a été lancée hors pipeline, sans les 2 tests
d'intégration : 146 tests et 94,5 % de couverture, contre 148 et 96,5 % dans Jenkins.

Les résultats des scénarios Cassandra sont dans [../cassandra](../cassandra/README.md).
