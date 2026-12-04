"""Configure le SonarQube local : python scripts/sonar_setup.py (rejouable).

Change le mot de passe admin par défaut, crée le projet, son Quality Gate et le
webhook vers Jenkins, puis enregistre un token d'analyse dans .env. Aucun secret n'est affiché.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import requests
from dotenv import dotenv_values, set_key

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
PROJECT_KEY = "urban-mobility"
PROJECT_NAME = "Real-Time Urban Mobility Intelligence"
GATE_NAME = "mobility"
TOKEN_NAME = "ci-analysis"
WEBHOOK_NAME = "jenkins"
WEBHOOK_URL = "http://jenkins:8080/sonarqube-webhook/"

# (métrique, opérateur, seuil d'échec), sur l'ensemble du code.
CONDITIONS = (
    ("coverage", "LT", "80"),
    ("duplicated_lines_density", "GT", "2.9"),
    ("software_quality_blocker_issues", "GT", "0"),
    ("software_quality_reliability_rating", "GT", "1"),
    ("software_quality_security_rating", "GT", "1"),
)


class SonarClient:
    def __init__(self, url: str, password: str):
        self.url = url.rstrip("/")
        self.auth = ("admin", password)

    def call(self, method: str, path: str, **params):
        response = requests.request(
            method, f"{self.url}/api/{path}", auth=self.auth, timeout=30,
            **{"params" if method == "GET" else "data": params},
        )
        if not response.ok:
            raise RuntimeError(f"{path} : {response.status_code} {response.text[:300]}")
        return response.json() if response.content else {}


def secure_admin(url: str, password: str) -> None:
    """Remplace le mot de passe initial admin/admin s'il est encore actif."""
    initial = SonarClient(url, "admin")
    if initial.call("GET", "authentication/validate")["valid"]:
        initial.call("POST", "users/change_password", login="admin",
                     previousPassword="admin", password=password)


def ensure_project(client: SonarClient) -> None:
    found = client.call("GET", "projects/search", projects=PROJECT_KEY)["components"]
    if not found:
        client.call("POST", "projects/create", project=PROJECT_KEY, name=PROJECT_NAME,
                    mainBranch="dev")


def ensure_gate(client: SonarClient) -> None:
    gates = client.call("GET", "qualitygates/list")["qualitygates"]
    if GATE_NAME not in [gate["name"] for gate in gates]:
        client.call("POST", "qualitygates/create", name=GATE_NAME)
    shown = client.call("GET", "qualitygates/show", name=GATE_NAME)
    existing = {condition["metric"] for condition in shown.get("conditions", [])}
    for metric, operator, error in CONDITIONS:
        if metric not in existing:
            client.call("POST", "qualitygates/create_condition", gateName=GATE_NAME,
                        metric=metric, op=operator, error=error)
    client.call("POST", "qualitygates/select", gateName=GATE_NAME, projectKey=PROJECT_KEY)


def ensure_webhook(client: SonarClient) -> None:
    """Prévient Jenkins du verdict. L'adresse est privée : la validation est levée."""
    client.call("POST", "settings/set", key="sonar.validateWebhooks", value="false")
    hooks = client.call("GET", "webhooks/list", project=PROJECT_KEY)["webhooks"]
    if WEBHOOK_NAME not in [hook["name"] for hook in hooks]:
        client.call("POST", "webhooks/create", name=WEBHOOK_NAME, url=WEBHOOK_URL,
                    project=PROJECT_KEY)


def ensure_token(client: SonarClient, env: dict) -> None:
    if env.get("SONAR_TOKEN"):
        return
    client.call("POST", "user_tokens/revoke", name=TOKEN_NAME)
    token = client.call("POST", "user_tokens/generate", name=TOKEN_NAME,
                        type="PROJECT_ANALYSIS_TOKEN", projectKey=PROJECT_KEY)["token"]
    set_key(str(ENV_FILE), "SONAR_TOKEN", token, quote_mode="never")


def main() -> int:
    env = {**dotenv_values(ENV_FILE), **os.environ}
    password = env.get("SONAR_ADMIN_PASSWORD")
    if not password:
        sys.stderr.write("SONAR_ADMIN_PASSWORD manquant dans .env\n")
        return 1
    url = env.get("SONAR_URL") or "http://localhost:9000"
    try:
        secure_admin(url, password)
        client = SonarClient(url, password)
        ensure_project(client)
        ensure_gate(client)
        ensure_webhook(client)
        ensure_token(client, env)
    except (requests.RequestException, RuntimeError) as exc:
        sys.stderr.write(f"Configuration SonarQube en échec : {exc}\n")
        return 1
    sys.stdout.write("SonarQube configuré.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
