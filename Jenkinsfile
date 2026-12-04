// Chaîne CI/CD. Toute étape en échec arrête les suivantes.
// La publication et le déploiement n'ont lieu que pour la branche dev.
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        timeout(time: 45, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }

    // Jenkins n'a pas d'URL publique : il interroge GitHub toutes les 2 minutes.
    triggers { pollSCM('H/2 * * * *') }

    environment {
        CI_NETWORK = 'mobility-ci_default'
        PYTHON = '.venv/bin/python'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                script {
                    env.IMAGE_TAG = sh(script: 'git rev-parse --short=7 HEAD', returnStdout: true).trim()
                }
                echo "Commit ${env.IMAGE_TAG} (${env.GIT_BRANCH})"
            }
        }

        stage('Préparation') {
            steps {
                sh '''
                    uv venv --clear --python 3.12 .venv
                    uv pip install --python "$PYTHON" -r requirements.txt
                '''
            }
        }

        stage('Tests et couverture') {
            steps {
                // PostgreSQL jetable pour les tests d'intégration.
                sh '''
                    set +x
                    export POSTGRES_PASSWORD="$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \\n')"
                    export POSTGRES_HOST="ci-postgres-$BUILD_NUMBER" POSTGRES_PORT=5432
                    export POSTGRES_DB=mobility POSTGRES_USER=mobility RUN_INTEGRATION=1
                    trap 'docker rm -f "$POSTGRES_HOST" >/dev/null' EXIT
                    docker run -d --name "$POSTGRES_HOST" --network "$CI_NETWORK" \
                        -e POSTGRES_DB -e POSTGRES_USER -e POSTGRES_PASSWORD postgres:17-alpine >/dev/null
                    for i in $(seq 1 60); do
                        docker exec "$POSTGRES_HOST" pg_isready -h 127.0.0.1 -U mobility >/dev/null && break
                        sleep 1
                    done
                    set -x
                    "$PYTHON" -m pytest --cov --cov-report=term \
                        --cov-report=xml:reports/coverage.xml --junitxml=reports/junit.xml
                '''
            }
            post {
                always {
                    junit 'reports/junit.xml'
                    archiveArtifacts artifacts: 'reports/*.xml', allowEmptyArchive: true
                }
            }
        }

        stage('Analyse SonarQube') {
            steps {
                withSonarQubeEnv('sonarqube') {
                    // Le scanner partage le volume de Jenkins ; le verdict est lu à l'étape suivante.
                    sh '''
                        docker run --rm --volumes-from "$(hostname)" -w "$WORKSPACE" \
                            --network "$CI_NETWORK" --user "$(id -u):$(id -g)" \
                            -e SONAR_HOST_URL -e SONAR_TOKEN="$SONAR_AUTH_TOKEN" \
                            -e SONAR_USER_HOME=/tmp/.sonar \
                            sonarsource/sonar-scanner-cli:12.5 -Dsonar.qualitygate.wait=false \
                            -Dsonar.working.directory="$WORKSPACE/.scannerwork"
                    '''
                }
            }
        }

        stage('Quality Gate') {
            steps {
                timeout(time: 10, unit: 'MINUTES') {
                    waitForQualityGate abortPipeline: true
                }
            }
        }

        stage('Construction des images') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub',
                        usernameVariable: 'DOCKERHUB_NAMESPACE', passwordVariable: 'UNUSED')]) {
                    sh 'scripts/build_images.sh'
                }
            }
        }

        stage('Publication Docker Hub') {
            when { expression { env.GIT_BRANCH == 'origin/dev' } }
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub',
                        usernameVariable: 'DOCKERHUB_NAMESPACE', passwordVariable: 'DOCKERHUB_TOKEN')]) {
                    sh '''
                        export DOCKER_CONFIG="$(mktemp -d)"
                        trap 'rm -rf "$DOCKER_CONFIG"' EXIT
                        printf '%s' "$DOCKERHUB_TOKEN" |
                            docker login -u "$DOCKERHUB_NAMESPACE" --password-stdin
                        scripts/build_images.sh --push
                    '''
                }
            }
        }

        stage('Déploiement Kubernetes') {
            when { expression { env.GIT_BRANCH == 'origin/dev' } }
            steps {
                withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
                    sh '''
                        SKIP_BOOTSTRAP=1 APP_URL=http://k3d-mobility-serverlb \
                            scripts/deploy_k8s.sh "$IMAGE_TAG"
                    '''
                }
            }
        }

        stage('Vérification') {
            when { expression { env.GIT_BRANCH == 'origin/dev' } }
            steps {
                withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
                    sh '''
                        kubectl --context k3d-mobility -n mobility get deployments,statefulsets,pods -o wide
                        for path in /api/health /api/ingestion/latest "/api/vehicles?limit=1" /; do
                            curl -fsS -o /dev/null -w "%{http_code} $path\\n" \
                                --retry 5 --retry-all-errors "http://k3d-mobility-serverlb$path"
                        done
                    '''
                }
            }
        }
    }
}
