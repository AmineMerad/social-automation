#!/usr/bin/env bash
# Copy Playwright session cookies (and optionally .env) to the VPS.
#
# Usage:
#   ./deploy/upload-sessions.sh user@your-vps
#   ./deploy/upload-sessions.sh user@your-vps /opt/social-automation
#   ./deploy/upload-sessions.sh --env user@your-vps
#
# Run login scripts on your Mac first:
#   python scripts/linkedin_login.py
#   python scripts/x_login.py
#   python scripts/instagram_login.py
#   python scripts/tiktok_login.py
set -euo pipefail

UPLOAD_ENV=false
REMOTE=""
REMOTE_DIR="/opt/social-automation"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --env)
      UPLOAD_ENV=true
      shift
      ;;
    -h|--help)
      sed -n '2,12p' "$0"
      exit 0
      ;;
    *)
      if [[ -z "$REMOTE" ]]; then
        REMOTE="$1"
      else
        REMOTE_DIR="$1"
      fi
      shift
      ;;
  esac
done

if [[ -z "$REMOTE" ]]; then
  echo "Usage: $0 [--env] user@host [/remote/path]" >&2
  exit 1
fi

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

SESSION_FILES=(data/*_session.json)
if ! compgen -G "data/*_session.json" > /dev/null; then
  echo "No session files in data/ — run scripts/*_login.py on this machine first." >&2
  exit 1
fi

echo "→ Ensuring ${REMOTE}:${REMOTE_DIR}/data exists"
ssh "$REMOTE" "mkdir -p '${REMOTE_DIR}/data'"

echo "→ Uploading session cookies"
scp "${SESSION_FILES[@]}" "${REMOTE}:${REMOTE_DIR}/data/"

if $UPLOAD_ENV; then
  if [[ ! -f .env ]]; then
    echo ".env not found — copy .env.example and fill it in first." >&2
    exit 1
  fi
  echo "→ Uploading .env"
  scp .env "${REMOTE}:${REMOTE_DIR}/.env"
fi

echo "✓ Done. On the VPS:"
echo "    cd ${REMOTE_DIR} && docker compose restart scheduler"
echo "    docker compose logs -f scheduler"
