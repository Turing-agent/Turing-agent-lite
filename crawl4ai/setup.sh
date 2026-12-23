#!/usr/bin/env bash
# Starts self-hosted Crawl4AI (unlimited web scraping & screenshots) for Turing-Agent Lite.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_EXAMPLE="${SCRIPT_DIR}/.env.example"
ENV_FILE="${SCRIPT_DIR}/.env"
COMPOSE_FILE="${SCRIPT_DIR}/docker-compose.yml"

if [ ! -f "$ENV_FILE" ]; then
  if command -v openssl >/dev/null 2>&1; then
    TOKEN="$(openssl rand -hex 24)"
  else
    TOKEN="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
  fi
  sed "s/^CRAWL4AI_API_TOKEN=$/CRAWL4AI_API_TOKEN=${TOKEN}/" "$ENV_EXAMPLE" > "$ENV_FILE"
  echo "[Crawl4AI] Created ${ENV_FILE} with generated CRAWL4AI_API_TOKEN (gitignored)."
else
  echo "[Crawl4AI] Existing .env found — keeping current token."
fi

if [ "${1:-}" = "--skip-start" ]; then
  echo "[Crawl4AI] --skip-start specified; skipping docker compose up."
  exit 0
fi

docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" up -d
PORT="$(grep -E '^CRAWL4AI_PORT=' "$ENV_FILE" | head -n1 | cut -d= -f2- || echo 11235)"
echo "[Crawl4AI] Started on http://localhost:${PORT:-11235} (health: /health)."
echo "Set CRAWL4AI_BASE_URL and CRAWL4AI_API_TOKEN on your Turing-Agent Lite backend."
