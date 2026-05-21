# Azure Deployment

This folder contains the scalable Azure deployment for the NBA Fullstack app.

## Architecture

- **Azure Container Apps** runs separate frontend and backend containers.
- **Azure Container Registry** stores Docker images.
- **External MySQL-compatible database** stores app data for the no-pay scalable demo path.
- **Azure Database for MySQL Flexible Server** is available as a production Azure-native option when your subscription allows it.
- **Log Analytics** collects Container Apps logs.
- **Container Apps autoscaling** scales frontend and backend containers by HTTP load.

The frontend stays public. The backend uses internal Container Apps ingress and is reached through the frontend Nginx `/api` proxy.

For Azure student subscriptions that cannot provision managed MySQL, the recommended scalable demo path is **Azure Container Apps + external free MySQL-compatible database**, such as TiDB Cloud Serverless. This keeps the backend stateless, so it can scale to multiple replicas.

The Docker MySQL path is also available, but it keeps the backend at one replica because the database lives with that backend app.

## Prerequisites

Install:

- Azure CLI
- Docker

On macOS with Homebrew:

```bash
brew install azure-cli
```

Login:

```bash
az login
az account show
```

If you have multiple Azure subscriptions:

```bash
az account list --output table
az account set --subscription YOUR_SUBSCRIPTION_ID
```

## 1. Deploy Base Infrastructure

From the repo root:

```bash
bash Azure/scripts/deploy-base.sh
```

This creates `Azure/.env` with generated secrets, then deploys:

- resource group
- Azure Container Registry
- Container Apps environment
- Log Analytics workspace
- MySQL Flexible Server
- MySQL database

`Azure/.env` is ignored by Git.

## Recommended Student Path: External MySQL

Use this when you want frontend and backend on Azure Container Apps, scalable backend replicas, and no Azure managed MySQL cost.

Create a free MySQL-compatible database, for example TiDB Cloud Serverless, then put the connection values in `Azure/.env`:

```bash
cp Azure/.env.external-db.example Azure/.env
```

Edit:

```env
DB_HOST=...
DB_PORT=4000
DB_NAME=nba_predictor
DB_USER=...
DB_PASSWORD=...
DB_SSL=true
```

From the repo root:

```bash
bash Azure/scripts/deploy-base-external-db.sh
bash Azure/scripts/build-and-push.sh
export BACKEND_IMAGE=...
export FRONTEND_IMAGE=...
bash Azure/scripts/deploy-app-external-db.sh
```

From inside the `Azure/` folder:

```bash
bash scripts/deploy-base-external-db.sh
bash scripts/build-and-push.sh
export BACKEND_IMAGE=...
export FRONTEND_IMAGE=...
bash scripts/deploy-app-external-db.sh
```

This deploys:

- Azure Container Registry
- Container Apps environment
- scalable frontend Container App
- scalable backend Container App
- external MySQL-compatible database connection

## Student Path: MySQL In Docker

Use this only when you do not want an external database provider.

This mode runs MySQL in Docker as a backend sidecar and keeps the backend at one replica. It is appropriate for a demo/student deployment, not production-grade database persistence.

From the repo root:

```bash
bash Azure/scripts/deploy-base-docker-mysql.sh
bash Azure/scripts/build-and-push.sh
export BACKEND_IMAGE=...
export FRONTEND_IMAGE=...
bash Azure/scripts/deploy-app-docker-mysql.sh
```

From inside the `Azure/` folder:

```bash
bash scripts/deploy-base-docker-mysql.sh
bash scripts/build-and-push.sh
export BACKEND_IMAGE=...
export FRONTEND_IMAGE=...
bash scripts/deploy-app-docker-mysql.sh
```

This deploys:

- Azure Container Registry
- Container Apps environment
- frontend Container App
- backend Container App
- MySQL `mysql:8.0` Docker sidecar inside the backend Container App

## 2. Build And Push Images

```bash
bash Azure/scripts/build-and-push.sh
```

Copy and run the two exported values printed at the end:

```bash
export BACKEND_IMAGE=...
export FRONTEND_IMAGE=...
```

## 3. Deploy The App

```bash
bash Azure/scripts/deploy-app.sh
```

The script prints the public frontend URL and health check URLs.

After first deploy, save the real frontend URL into `Azure/.env`:

```bash
perl -0pi -e 's|FRONTEND_URL=.*|FRONTEND_URL=https://YOUR_FRONTEND_URL|' Azure/.env
```

Then redeploy the app once:

```bash
bash Azure/scripts/deploy-app.sh
```

## Updating The App

After code changes:

```bash
export IMAGE_TAG=$(git rev-parse --short HEAD)
bash Azure/scripts/build-and-push.sh
export BACKEND_IMAGE=...
export FRONTEND_IMAGE=...
bash Azure/scripts/deploy-app.sh
```

## Useful Checks

```bash
az containerapp list --resource-group nba-fullstack-prod-rg --output table
az containerapp logs show --resource-group nba-fullstack-prod-rg --name nba-fullstack-prod-backend --follow
az containerapp logs show --resource-group nba-fullstack-prod-rg --name nba-fullstack-prod-frontend --follow
```

Health endpoints:

```text
https://YOUR_FRONTEND_URL/health
https://YOUR_FRONTEND_URL/api/health
```

## Region Capacity Errors

If MySQL fails with:

```text
ProvisionNotSupportedForRegion
```

your Azure subscription cannot create MySQL Flexible Server in the selected region. Check alternatives:

```bash
bash Azure/scripts/check-mysql-regions.sh
```

Then update `Azure/.env`, for example:

```bash
perl -0pi -e 's|AZURE_LOCATION=.*|AZURE_LOCATION=westus3|' Azure/.env
bash Azure/scripts/deploy-base.sh
```

If your student subscription says it cannot create more than one Container Apps Environment in a region, reuse the existing base resources:

```bash
bash Azure/scripts/use-existing-base.sh
```

From inside the `Azure/` folder:

```bash
bash scripts/use-existing-base.sh
```

## Cost Note

Azure Container Apps can scale down when idle depending on configuration, but this template keeps one replica warm for the frontend and backend. MySQL Flexible Server and ACR also incur cost.
