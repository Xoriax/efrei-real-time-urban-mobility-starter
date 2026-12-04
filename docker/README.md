# Images et lancement conteneurisé

## Images

| Image | Contenu | Port |
|---|---|---|
| `urban-mobility-api` | API FastAPI | 8000 |
| `urban-mobility-etl` | collecte périodique | aucun |
| `urban-mobility-dashboard` | dashboard Streamlit | 8501 |

Construction en deux étapes sur `python:3.12.16-slim`, utilisateur non root (10001),
dépendances figées dans `docker/requirements/*.txt`. Le `.dockerignore` n'autorise que
les dossiers de code : ni `.env`, ni `.git`, ni tests.

Images publiées (publiques) :

- https://hub.docker.com/r/x0ria/urban-mobility-api
- https://hub.docker.com/r/x0ria/urban-mobility-etl
- https://hub.docker.com/r/x0ria/urban-mobility-dashboard

## Construire et publier

```bash
scripts/build_images.sh                  # local/urban-mobility-*:<commit> et :<VERSION>

docker login -u <utilisateur>            # avec un token d'accès, jamais dans le dépôt
DOCKERHUB_NAMESPACE=<utilisateur> scripts/build_images.sh --push
```

La publication est refusée si des modifications ne sont pas commitées. La version se
change dans le fichier `VERSION`.

## Lancer la pile complète

```bash
cp .env.example .env     # renseigner POSTGRES_PASSWORD
docker compose --env-file .env -f docker/compose.yml --profile app up -d --wait
```

Dashboard : http://localhost:8501 · API : http://localhost:8000/docs

Pour des images publiées, définir `DOCKERHUB_NAMESPACE` et `IMAGE_TAG`.
Sans `--profile app`, seules les bases démarrent.

## Mettre à jour les dépendances d'une image

```bash
cd docker/requirements
uv pip compile --python-version 3.12 --python-platform linux api.in -o api.txt
```

## Intégration continue

`compose.ci.yml` démarre SonarQube et Jenkins : voir [le pipeline](../docs/pipeline.md).
