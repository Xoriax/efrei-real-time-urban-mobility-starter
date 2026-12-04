# Pipeline CI/CD

Jenkins et SonarQube tournent en local avec Docker Compose
(`docker/compose.ci.yml`). Le pipeline est décrit dans le [`Jenkinsfile`](../Jenkinsfile).

## Étapes

| Étape | Contenu | Branche |
|---|---|---|
| Checkout | récupère le commit ; son SHA court devient le tag d'image | toutes |
| Préparation | environnement Python 3.12 et dépendances | toutes |
| Tests et couverture | pytest avec un PostgreSQL jetable ; rapports JUnit et couverture | toutes |
| Analyse SonarQube | scanner en conteneur | toutes |
| Quality Gate | `waitForQualityGate abortPipeline: true` | toutes |
| Construction des images | `scripts/build_images.sh` | toutes |
| Publication Docker Hub | tags SHA et version | `dev` |
| Déploiement Kubernetes | `scripts/deploy_k8s.sh <sha>` ; attend les rollouts | `dev` |
| Vérification | état des workloads, réponses de l'API et du dashboard | `dev` |

Une étape en échec arrête les suivantes. Un Quality Gate rouge empêche donc la
construction, la publication et le déploiement.

**Déclenchement** : Jenkins n'ayant pas d'URL publique, GitHub ne peut pas l'appeler.
Il interroge le dépôt toutes les 2 minutes (`pollSCM`) et lance le pipeline après un push.

## Installation

Prérequis : le cluster déployé une première fois ([k8s](../k8s/README.md)) et `.env`
créé depuis `.env.example`.

1. Dans `.env`, renseigner `SONAR_DB_PASSWORD`, `SONAR_ADMIN_PASSWORD`,
   `DOCKERHUB_USERNAME` et `DOCKERHUB_TOKEN` (token d'accès, droits *Read & Write*).
2. Démarrer SonarQube et le configurer (projet, Quality Gate, webhook, token) :

   ```bash
   docker compose --env-file .env -f docker/compose.ci.yml up -d sonar-db sonarqube
   python scripts/sonar_setup.py      # quand http://localhost:9000 répond
   ```

3. Créer le compte de déploiement et le mot de passe Jenkins, puis démarrer Jenkins :

   ```bash
   scripts/jenkins_setup.sh
   docker compose --env-file .env -f docker/compose.ci.yml up -d --build jenkins
   ```

4. Ouvrir http://localhost:8081 (utilisateur `admin`, mot de passe
   `JENKINS_ADMIN_PASSWORD` de `.env`), puis lancer une première fois le job
   `urban-mobility`. Ce premier lancement active la surveillance du dépôt.

Après une modification de `.env`, relancer la commande `up -d jenkins`.

## Credentials

Créés au démarrage par `docker/jenkins/casc.yaml` à partir des variables de `.env`.
Aucune valeur n'est dans Git.

| Identifiant Jenkins | Variables | Usage |
|---|---|---|
| `dockerhub` | `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` | publication des images |
| `sonar-token` | `SONAR_TOKEN` | analyse du projet `urban-mobility` |
| `kubeconfig` | `KUBECONFIG_B64` | déploiement |

Le compte Kubernetes (`k8s/ci/rbac.yaml`) ne peut ni lire les Secrets, ni supprimer des
ressources, ni consulter les autres namespaces. Le Secret de l'application est créé une
fois par l'administrateur avec `scripts/deploy_k8s.sh`.

## Retour arrière

Voir [k8s/README.md](../k8s/README.md#mettre-à-jour-et-revenir-en-arrière). Redéployer
un ancien commit : `scripts/deploy_k8s.sh <ancien-sha>`.

## Preuve d'un blocage par le Quality Gate

Dans SonarQube, *Quality Gates* → `mobility`, passer le seuil de couverture à 99 %,
lancer le job : l'étape *Quality Gate* échoue et les suivantes sont ignorées. Remettre
ensuite le seuil à 80 %.

## Limites

- Le conteneur Jenkins accède au socket Docker, ce qui équivaut aux droits root sur le
  moteur Docker. Acceptable pour un poste local, pas pour un serveur partagé.
- Les secrets passés à Jenkins par l'environnement sont visibles avec `docker inspect`.
- Le tag de version (`1.0.0`) est réécrit à chaque publication ; seul le tag SHA
  identifie un commit.
- Le déploiement vise le cluster local, pas un serveur distant.
