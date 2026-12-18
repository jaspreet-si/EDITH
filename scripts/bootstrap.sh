#!/usr/bin/env bash
#
# Bring up a working local EDITH development environment.
#
#   ./scripts/bootstrap.sh
#
# Creates .env if missing, starts PostgreSQL and Redis, creates a virtualenv, installs the
# project, and applies migrations. Safe to re-run.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

PYTHON_BIN="${PYTHON_BIN:-python3.13}"

if ! command -v "${PYTHON_BIN}" >/dev/null 2>&1; then
  echo "error: ${PYTHON_BIN} not found. Install Python 3.13 or set PYTHON_BIN." >&2
  exit 1
fi

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "created .env from .env.example"
fi

echo "starting postgres and redis"
docker compose up -d postgres redis

if [[ ! -d .venv ]]; then
  echo "creating virtualenv with ${PYTHON_BIN}"
  "${PYTHON_BIN}" -m venv .venv
fi

echo "installing the project"
./.venv/bin/python -m pip install --quiet --upgrade pip
./.venv/bin/python -m pip install --quiet -e ".[dev]"

# The containers publish on localhost, while .env targets the compose network.
export EDITH_DATABASE_URL="${EDITH_DATABASE_URL:-postgresql+asyncpg://edith:edith@localhost:5432/edith}"
export EDITH_REDIS_URL="${EDITH_REDIS_URL:-redis://localhost:6379/0}"

echo "waiting for postgres"
for _ in $(seq 1 30); do
  if docker compose exec -T postgres pg_isready -U edith -d edith >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

echo "applying migrations"
./.venv/bin/alembic upgrade head

cat <<'EOF'

Ready.

  source .venv/bin/activate
  export EDITH_DATABASE_URL="postgresql+asyncpg://edith:edith@localhost:5432/edith"
  export EDITH_REDIS_URL="redis://localhost:6379/0"
  uvicorn apps.api.app.main:create_app --factory --reload

  pytest                       run the full suite
  pytest -m "not integration"  run without services
EOF
