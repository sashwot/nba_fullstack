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
  echo "$ENV_FILE not found. Create it from Azure/.env.external-db.example first."
  exit 1
fi

set -a
source "$ENV_FILE"
set +a

SOURCE_RESOURCE_GROUP="${SOURCE_RESOURCE_GROUP:-nba-fullstack-prod-rg}"

ACR_NAME="$(az acr list \
  --resource-group "$SOURCE_RESOURCE_GROUP" \
  --query "[0].name" \
  --output tsv)"

ACR_LOGIN_SERVER="$(az acr show \
  --resource-group "$SOURCE_RESOURCE_GROUP" \
  --name "$ACR_NAME" \
  --query loginServer \
  --output tsv)"

CONTAINER_APPS_ENVIRONMENT_ID="$(az containerapp env list \
  --resource-group "$SOURCE_RESOURCE_GROUP" \
  --query "[0].id" \
  --output tsv)"

CONTAINER_APPS_ENVIRONMENT_NAME="$(az containerapp env list \
  --resource-group "$SOURCE_RESOURCE_GROUP" \
  --query "[0].name" \
  --output tsv)"

if [ -z "$ACR_NAME" ] || [ -z "$CONTAINER_APPS_ENVIRONMENT_ID" ]; then
  echo "Could not find ACR and Container Apps Environment in $SOURCE_RESOURCE_GROUP."
  echo "Set SOURCE_RESOURCE_GROUP to the resource group that already has them."
  exit 1
fi

az group create \
  --name "$AZURE_RESOURCE_GROUP" \
  --location "$AZURE_LOCATION"

az deployment group create \
  --name base \
  --resource-group "$AZURE_RESOURCE_GROUP" \
  --template-file Azure/bicep/existing-base-outputs.bicep \
  --parameters \
    acrName="$ACR_NAME" \
    acrLoginServer="$ACR_LOGIN_SERVER" \
    containerAppsEnvironmentId="$CONTAINER_APPS_ENVIRONMENT_ID" \
    containerAppsEnvironmentName="$CONTAINER_APPS_ENVIRONMENT_NAME"

az deployment group show \
  --resource-group "$AZURE_RESOURCE_GROUP" \
  --name base \
  --query properties.outputs
