#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
cd "$REPO_ROOT"

ENV_FILE="${ENV_FILE:-Azure/.env}"

if ! command -v az >/dev/null 2>&1; then
  echo "Azure CLI is not installed. Install it first: brew install azure-cli"
  exit 1
fi

if [ ! -f "$ENV_FILE" ]; then
  echo "$ENV_FILE not found. Run bash Azure/scripts/deploy-base.sh first."
  exit 1
fi

set -a
source "$ENV_FILE"
set +a

IMAGE_TAG="${IMAGE_TAG:-$(git rev-parse --short HEAD)}"

ACR_NAME="$(az deployment group show \
  --resource-group "$AZURE_RESOURCE_GROUP" \
  --name base \
  --query properties.outputs.acrName.value \
  --output tsv)"

ACR_LOGIN_SERVER="$(az deployment group show \
  --resource-group "$AZURE_RESOURCE_GROUP" \
  --name base \
  --query properties.outputs.acrLoginServer.value \
  --output tsv)"

az acr login --name "$ACR_NAME"

BACKEND_IMAGE="${ACR_LOGIN_SERVER}/backend:${IMAGE_TAG}"
FRONTEND_IMAGE="${ACR_LOGIN_SERVER}/frontend:${IMAGE_TAG}"

docker build --platform linux/amd64 -t "$BACKEND_IMAGE" ./backend
docker push "$BACKEND_IMAGE"

docker build --platform linux/amd64 -f frontend/Dockerfile.azure -t "$FRONTEND_IMAGE" ./frontend
docker push "$FRONTEND_IMAGE"

cat <<EOF
export BACKEND_IMAGE=$BACKEND_IMAGE
export FRONTEND_IMAGE=$FRONTEND_IMAGE
EOF
