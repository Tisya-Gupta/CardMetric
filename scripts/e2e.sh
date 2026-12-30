#!/usr/bin/env bash
# Runs the browser tests against a production build of the web app, the real API and a throwaway database.
# Usage: scripts/e2e.sh [playwright arguments]. Needs PostgreSQL from docker compose.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD

export APP_ENV=local RATE_LIMIT_ENABLED=false LLM_BASE_URL= SMTP_HOST= LOG_LEVEL=WARNING
export DATABASE_URL=${E2E_DATABASE_URL:-postgresql+psycopg://cardmetric:cardmetric@localhost:5433/cardmetric_e2e}
export PUBLIC_WEB_URL=http://localhost:3100 ALLOWED_ORIGINS='["http://localhost:3100"]'
export BACKEND_URL=http://127.0.0.1:8100
export STORAGE_DIR
STORAGE_DIR=$(mktemp -d)

pids=()
stop() {
  for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done
  rm -rf "$STORAGE_DIR"
}
trap stop EXIT

# The web build and the database do not depend on each other, so they are prepared side by side.
cd "$root/frontend"
build=
if [ -z "${E2E_SKIP_BUILD:-}" ]; then
  npx next build &
  build=$!
fi

cd "$root/backend"
uv run python -m app.cli.reset_database --yes
uv run alembic upgrade head
uv run python -m app.cli.seed --demo
uv run uvicorn app.main:app --port 8100 --log-level warning &
pids+=($!)

cd "$root/frontend"
[ -z "$build" ] || wait "$build"
rm -rf .next/standalone/.next/static && cp -R .next/static .next/standalone/.next/static
[ ! -d public ] || cp -R public .next/standalone/
PORT=3100 HOSTNAME=localhost node .next/standalone/server.js &
pids+=($!)

for url in http://127.0.0.1:8100/api/v1/health http://localhost:3100/login; do
  for _ in $(seq 60); do curl -fsS -o /dev/null "$url" 2>/dev/null && break || sleep 1; done
done

npx playwright test "$@"
