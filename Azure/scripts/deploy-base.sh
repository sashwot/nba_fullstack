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
AZURE_RESOURCE_GROUP=nba-fullstack-prod-rg
APP_NAME=nba-fullstack
ENVIRONMENT=prod
DB_NAME=nba_predictor
DB_ADMIN_USER=appadmin
DB_ADMIN_PASSWORD=Az9$(random_alnum 29)
SECRET_KEY=$(random_alnum 48)
COLLEGE_FOOTBALL_DATA_API_KEY=
FRONTEND_URL=http://localhost
EOF
  echo "Created $ENV_FILE with generated secrets."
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
  --template-file Azure/bicep/base.bicep \
  --parameters \
    appName="$APP_NAME" \
    environment="$ENVIRONMENT" \
    location="$AZURE_LOCATION" \
    dbName="$DB_NAME" \
    dbAdminUser="$DB_ADMIN_USER" \
    dbAdminPassword="$DB_ADMIN_PASSWORD"

az deployment group show \
  --resource-group "$AZURE_RESOURCE_GROUP" \
  --name base \
  --query properties.outputs
