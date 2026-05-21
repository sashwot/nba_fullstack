# AWS Deployment

This folder contains the scalable AWS deployment for the NBA Fullstack app.

## Architecture

- **ECS Fargate** runs separate frontend and backend services.
- **Application Load Balancer** routes:
  - `/api/*` to FastAPI
  - everything else to the React/Nginx frontend
- **ECR** stores Docker images.
- **RDS MySQL** stores app data.
- **Secrets Manager** stores the DB password and JWT secret.
- **ECS Service Auto Scaling** scales frontend and backend tasks from 2 to 6 tasks by CPU.

## Prerequisites

Install and configure:

- AWS CLI
- Docker

Then authenticate:

```bash
aws configure
```

Set your region:

```bash
export AWS_REGION=us-east-1
```

## 1. Deploy Base Infrastructure

From the repo root:

```bash
bash AWS/scripts/deploy-base.sh
```

This creates VPC, ECR repositories, ECS cluster, RDS MySQL, and secrets.

## 2. Build And Push Images

```bash
bash AWS/scripts/build-and-push.sh
```

Copy the two output lines:

```bash
export BACKEND_IMAGE_URI=...
export FRONTEND_IMAGE_URI=...
```

## 3. First App Deploy

For the first deployment, use a placeholder frontend URL. The app stack will output the final ALB URL.

```bash
export FRONTEND_URL=http://placeholder
bash AWS/scripts/deploy-app.sh
```

After it finishes, get the real URL from the `PublicUrl` output, then redeploy with the real value:

```bash
export FRONTEND_URL=http://YOUR_ALB_DNS_NAME
bash AWS/scripts/deploy-app.sh
```

Open that URL in the browser.

## Updating The App

After code changes:

```bash
export IMAGE_TAG=$(git rev-parse --short HEAD)
bash AWS/scripts/build-and-push.sh
export BACKEND_IMAGE_URI=...
export FRONTEND_IMAGE_URI=...
export FRONTEND_URL=http://YOUR_ALB_DNS_NAME
bash AWS/scripts/deploy-app.sh
```

## Useful Checks

```bash
aws ecs list-services --cluster nba-fullstack-prod
aws cloudformation describe-stacks --stack-name nba-fullstack-app
```

Health endpoints:

```text
http://YOUR_ALB_DNS_NAME/health
http://YOUR_ALB_DNS_NAME/api/health
```

## Cost Note

This runs two ECS services with at least two tasks each plus RDS and an ALB. It is scalable, but it costs more than a single EC2 Docker Compose deployment.
