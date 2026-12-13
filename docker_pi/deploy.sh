#!/bin/bash
# Copy this working tree to a Raspberry Pi and (re)start FRacker there.
# Usage: docker_pi/deploy.sh user@pi-address
set -euo pipefail

TARGET="${1:?Usage: docker_pi/deploy.sh user@pi-address}"
APP_DIR="finance_tracker"

cd "$(dirname "$0")/.."

if ! ssh "$TARGET" "test -f $APP_DIR/.env"; then
    echo "No ~/$APP_DIR/.env on $TARGET. Create it from docker_pi/env.example first." >&2
    exit 1
fi

# --delete keeps the Pi's copy exact. Excluded paths, including the Pi's .env, are left alone.
rsync -az --delete \
    --exclude='.env' --exclude='.git' --exclude='.DS_Store' \
    --exclude='__pycache__' --exclude='.pytest_cache' --exclude='.coverage' \
    --exclude='venv' --exclude='.venv' --exclude='instance' --exclude='logs' \
    --exclude='coverage_html' --exclude='site' --exclude='/docs' --exclude='/tests' \
    --exclude='/docker' --exclude='/docker_portable' --exclude='/deploy_*.sh' \
    ./ "$TARGET:$APP_DIR/"

ssh "$TARGET" "cd $APP_DIR && docker compose -f docker_pi/docker-compose.yml up -d --build"
echo "Deployed. Open http://${TARGET#*@}:1310"
