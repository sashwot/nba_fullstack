#!/usr/bin/env bash
set -euo pipefail

REGIONS=(
  eastus2
  centralus
  westus3
  westus2
  southcentralus
  canadacentral
  northeurope
  westeurope
)

if ! command -v az >/dev/null 2>&1; then
  echo "Azure CLI is not installed. Install it first: brew install azure-cli"
  exit 1
fi

echo "Checking Azure Database for MySQL Flexible Server SKU availability..."
echo

for region in "${REGIONS[@]}"; do
  if count="$(az mysql flexible-server list-skus \
    --location "$region" \
    --query "[?name=='Standard_B1ms'] | length(@)" \
    --output tsv 2>/dev/null)"; then
    if [ "${count:-0}" != "0" ]; then
      echo "OK    $region supports Standard_B1ms"
    else
      echo "SKIP  $region does not show Standard_B1ms"
    fi
  else
    echo "SKIP  $region unavailable or blocked for this subscription"
  fi
done

echo
echo "Pick an OK region, then update Azure/.env. Example:"
echo "  perl -0pi -e 's|AZURE_LOCATION=.*|AZURE_LOCATION=westus3|' Azure/.env"
