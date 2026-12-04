#!/usr/bin/env bash
# Tests avec couverture puis analyse SonarQube. Échoue si le Quality Gate est rouge.
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-.venv/bin/python}"
"$PYTHON" -m pytest -q --cov --cov-report=term \
  --cov-report=xml:reports/coverage.xml --junitxml=reports/junit.xml

docker compose --env-file .env -f docker/compose.ci.yml run --rm \
  --user "$(id -u):$(id -g)" -e SONAR_USER_HOME=/tmp/.sonar scanner
