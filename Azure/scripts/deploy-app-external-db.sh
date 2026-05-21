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

if [ ! -f "$ENV_FILE" ]; then
  echo "$ENV_FILE not found. Run bash Azure/scripts/deploy-base-external-db.sh first."
  exit 1
fi

set -a
source "$ENV_FILE"
set +a

: "${BACKEND_IMAGE:?Set BACKEND_IMAGE from Azure/scripts/build-and-push.sh output}"
: "${FRONTEND_IMAGE:?Set FRONTEND_IMAGE from Azure/scripts/build-and-push.sh output}"
: "${DB_HOST:?Set DB_HOST in Azure/.env}"
: "${DB_PORT:?Set DB_PORT in Azure/.env}"
: "${DB_NAME:?Set DB_NAME in Azure/.env}"
: "${DB_USER:?Set DB_USER in Azure/.env}"
: "${DB_PASSWORD:?Set DB_PASSWORD in Azure/.env}"
: "${SECRET_KEY:?Set SECRET_KEY in Azure/.env}"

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

ACR_USERNAME="$(az acr credential show \
  --name "$ACR_NAME" \
  --query username \
  --output tsv)"

ACR_PASSWORD="$(az acr credential show \
  --name "$ACR_NAME" \
  --query passwords[0].value \
  --output tsv)"

CONTAINER_APPS_ENVIRONMENT_ID="$(az deployment group show \
  --resource-group "$AZURE_RESOURCE_GROUP" \
  --name base \
  --query properties.outputs.containerAppsEnvironmentId.value \
  --output tsv)"

az deployment group create \
  --name app \
  --resource-group "$AZURE_RESOURCE_GROUP" \
  --template-file Azure/bicep/app.bicep \
  --parameters \
    appName="$APP_NAME" \
    environment="$ENVIRONMENT" \
    location="$AZURE_LOCATION" \
    containerAppsEnvironmentId="$CONTAINER_APPS_ENVIRONMENT_ID" \
    acrLoginServer="$ACR_LOGIN_SERVER" \
    acrUsername="$ACR_USERNAME" \
    acrPassword="$ACR_PASSWORD" \
    frontendImage="$FRONTEND_IMAGE" \
    backendImage="$BACKEND_IMAGE" \
    dbHost="$DB_HOST" \
    dbPort="$DB_PORT" \
    dbName="$DB_NAME" \
    dbUser="$DB_USER" \
    dbPassword="$DB_PASSWORD" \
    dbSsl="${DB_SSL:-false}" \
    dbSslCa="${DB_SSL_CA:-}" \
    secretKey="$SECRET_KEY" \
    collegeFootballDataApiKey="${COLLEGE_FOOTBALL_DATA_API_KEY:-}" \
    frontendUrl="${FRONTEND_URL:-http://localhost}"

FRONTEND_URL_OUTPUT="$(az deployment group show \
  --resource-group "$AZURE_RESOURCE_GROUP" \
  --name app \
  --query properties.outputs.frontendUrl.value \
  --output tsv)"

echo "Frontend URL: $FRONTEND_URL_OUTPUT"
echo "Health check: $FRONTEND_URL_OUTPUT/health"
echo "API health check: $FRONTEND_URL_OUTPUT/api/health"
echo
echo "To store the real frontend URL for future deploys:"
echo "  perl -0pi -e 's|FRONTEND_URL=.*|FRONTEND_URL=$FRONTEND_URL_OUTPUT|' Azure/.env"
