#!/usr/bin/env bash
# Construit les images, tagguées avec le commit et la version.
#   scripts/build_images.sh           construction locale
#   scripts/build_images.sh --push    construction puis publication (docker login requis)
set -euo pipefail
cd "$(dirname "$0")/.."

NAMESPACE="${DOCKERHUB_NAMESPACE:-local}"
VERSION="$(cat VERSION)"
TAG="$(git rev-parse --short=7 HEAD)"
# Un arbre modifié ne correspond à aucun commit : le tag le dit.
[ -z "$(git status --porcelain)" ] || TAG="$TAG-dirty"

if [ "${1:-}" = "--push" ]; then
  [ "$NAMESPACE" != "local" ] || { echo "Définir DOCKERHUB_NAMESPACE." >&2; exit 1; }
  case "$TAG" in *-dirty) echo "Committer avant de publier." >&2; exit 1 ;; esac
fi

for name in api etl dashboard; do
  image="$NAMESPACE/urban-mobility-$name"
  docker build -f "docker/$name.Dockerfile" \
    --label "org.opencontainers.image.revision=$(git rev-parse HEAD)" \
    --label "org.opencontainers.image.version=$VERSION" \
    -t "$image:$TAG" -t "$image:$VERSION" .
  if [ "${1:-}" = "--push" ]; then
    docker push "$image:$TAG"
    docker push "$image:$VERSION"
  fi
done
echo "IMAGE_TAG=$TAG"
