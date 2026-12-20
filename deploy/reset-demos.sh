#!/usr/bin/env bash
# Rebuild both demos' sample data. Runs nightly from cron (see server-setup.sh): visitors share the
# demo clock and Sam's account, so each day starts fresh on Monday 4 Jan 2027, 10am.
set -euo pipefail
cd /opt/mise
echo "== $(date -u '+%F %T') reset"
docker compose exec -T v1-api python -m mise_v1.seed | tail -1
docker compose exec -T v2-api python -m mise_v2.seed | tail -1
