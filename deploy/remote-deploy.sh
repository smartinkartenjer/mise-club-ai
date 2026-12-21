#!/usr/bin/env bash
# Run on the server by the Deploy workflow, as the deploy user, in /opt/mise:
#   ./remote-deploy.sh <image tag>
# Pulls the new images, restarts what changed, migrates v2's database and seeds any empty demo.
set -euo pipefail
cd /opt/mise
TAG="${1:?usage: remote-deploy.sh <tag>}"
sed -i '/^TAG=/d' .env && echo "TAG=$TAG" >> .env

docker compose pull --quiet
docker compose up -d --remove-orphans --wait --wait-timeout 180
docker compose exec -T v2-api alembic upgrade head

seeded() {  # true if the demo's database already has members
  docker compose exec -T "$1" psql -U mise -d "$2" -tAc "SELECT count(*) FROM members" 2>/dev/null | grep -qv '^0$'
}
seeded v1-db mise_v1 || docker compose exec -T v1-api python -m mise_v1.seed
seeded v2-db mise_v2 || { docker compose exec -T v2-api python -m mise_v2.seed \
  && docker compose exec -T v2-api python -m mise_v2.evals --ai || true; }

docker image prune -af --filter "until=72h" >/dev/null
echo "Deployed $TAG"
