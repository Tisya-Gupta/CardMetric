#!/usr/bin/env sh
# Regenerates the typed API contract used by the web app from the backend's OpenAPI document.
set -eu
cd "$(dirname "$0")/.."
(cd backend && uv run python -m app.cli.openapi) > frontend/openapi.json
(cd frontend && npm run --silent api:types)
