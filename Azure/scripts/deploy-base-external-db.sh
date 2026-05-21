#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
cd "$REPO_ROOT"

export DOTNET_BUNDLE_EXTRACT_BASE_DIR="${DOTNET_BUNDLE_EXTRACT_BASE_DIR:-${REPO_ROOT}/.azure-dotnet-bundle}"
mkdir -p "$DOTNET_BUNDLE_EXTRACT_BASE_DIR"

ENV_FILE="${ENV_FILE:-Azure/.env}"

if ! command -v az >/dev/null 2>&1; then
  echo "Azure CLI is not installed. Install it first: brew install azure-cli"
  exit 1
fi

random_alnum() {
  LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c "$1"
}

if [ ! -f "$ENV_FILE" ]; then
  cat > "$ENV_FILE" <<EOF
AZURE_LOCATION=eastus
AZURE_RESOURCE_GROUP=nba-fullstack-student-rg
APP_NAME=nba-fullstack
ENVIRONMENT=student
DB_HOST=replace-with-external-mysql-host
DB_PORT=4000
DB_NAME=nba_predictor
DB_USER=replace-with-db-user
DB_PASSWORD=replace-with-db-password
DB_SSL=true
DB_SSL_CA=
SECRET_KEY=$(random_alnum 48)
COLLEGE_FOOTBALL_DATA_API_KEY=
FRONTEND_URL=http://localhost
EOF
  echo "Created $ENV_FILE. Fill in DB_HOST, DB_USER, and DB_PASSWORD before deploying the app."
fi

set -a
source "$ENV_FILE"
set +a

az group create \
  --name "$AZURE_RESOURCE_GROUP" \
  --location "$AZURE_LOCATION"

az deployment group create \
  --name base \
  --resource-group "$AZURE_RESOURCE_GROUP" \
  --template-file Azure/bicep/base-docker-mysql.bicep \
  --parameters \
    appName="$APP_NAME" \
    environment="$ENVIRONMENT" \
    location="$AZURE_LOCATION"

az deployment group show \
  --resource-group "$AZURE_RESOURCE_GROUP" \
  --name base \
  --query properties.outputs
