#!/usr/bin/env bash
# First-time VPS setup for social-automation (Ubuntu 22.04 / 24.04).
#
# Run ON THE VPS as a user in the docker group (or root):
#   curl -fsSL .../bootstrap.sh | bash
#   — or —
#   ./deploy/bootstrap.sh
#
# Before running:
#   1. Clone/copy this repo to /opt/social-automation (or set INSTALL_DIR)
#   2. Create .env from .env.example and fill in API keys
#   3. From your Mac: ./deploy/upload-sessions.sh user@vps
set -euo pipefail

INSTALL_DIR="${INSTALL_DIR:-/opt/social-automation}"
REPO_URL="${REPO_URL:-}"

if [[ $(id -u) -ne 0 ]] && ! groups | grep -q '\bdocker\b'; then
  echo "Run as root or a user in the docker group." >&2
  exit 1
fi

install_docker() {
  if command -v docker >/dev/null 2>&1; then
    echo "✓ Docker already installed"
    return
  fi
  echo "→ Installing Docker..."
  apt-get update -qq
  apt-get install -y ca-certificates curl
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo \
    "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu \
    $(. /etc/os-release && echo "${VERSION_CODENAME}") stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -qq
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
  echo "✓ Docker installed"
}

clone_if_needed() {
  if [[ -f "${INSTALL_DIR}/main.py" ]]; then
    echo "✓ Repo present at ${INSTALL_DIR}"
    return
  fi
  if [[ -z "$REPO_URL" ]]; then
    echo "Repo not found at ${INSTALL_DIR} and REPO_URL is unset." >&2
    echo "Clone manually: git clone <url> ${INSTALL_DIR}" >&2
    exit 1
  fi
  echo "→ Cloning ${REPO_URL} → ${INSTALL_DIR}"
  git clone "$REPO_URL" "$INSTALL_DIR"
}

main() {
  if [[ $(id -u) -eq 0 ]]; then
    install_docker
  elif ! command -v docker >/dev/null 2>&1; then
    echo "Docker not found. Re-run as root once to install, or install Docker manually." >&2
    exit 1
  fi

  clone_if_needed
  cd "$INSTALL_DIR"

  mkdir -p data assets logs

  if [[ ! -f .env ]]; then
    if [[ -f .env.example ]]; then
      cp .env.example .env
      echo "→ Created .env from .env.example — edit ${INSTALL_DIR}/.env before going live"
    else
      echo "Missing .env — create it from .env.example" >&2
      exit 1
    fi
  fi

  SESSION_COUNT=$(find data -maxdepth 1 -name '*_session.json' 2>/dev/null | wc -l | tr -d ' ')
  if [[ "$SESSION_COUNT" -eq 0 ]]; then
    echo ""
    echo "⚠  No session files in data/ yet."
    echo "   On your Mac, run scripts/*_login.py then:"
    echo "   ./deploy/upload-sessions.sh --env user@$(hostname -I | awk '{print $1}')"
    echo ""
  fi

  echo "→ Building image"
  docker compose build

  echo "→ Initialising database"
  docker compose run --rm scheduler python main.py init

  echo "→ Starting scheduler"
  docker compose up -d

  echo ""
  echo "✓ Bootstrap complete"
  echo ""
  echo "Useful commands (run from ${INSTALL_DIR}):"
  echo "  docker compose logs -f          # tail scheduler logs"
  echo "  docker compose run --rm scheduler python main.py generate-month"
  echo "  docker compose run --rm scheduler python main.py list"
  echo "  docker compose run --rm scheduler python main.py preview 1"
  echo "  docker compose restart          # after uploading new session cookies"
}

main "$@"
