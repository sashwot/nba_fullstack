#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
cd "$REPO_ROOT"

APP_NAME="${APP_NAME:-nba-fullstack}"
BASE_STACK_NAME="${BASE_STACK_NAME:-${APP_NAME}-base}"
REGION="${AWS_REGION:-us-east-1}"
IMAGE_TAG="${IMAGE_TAG:-$(git rev-parse --short HEAD)}"
ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"

BACKEND_REPO="$(aws cloudformation describe-stacks \
  --region "$REGION" \
  --stack-name "$BASE_STACK_NAME" \
  --query "Stacks[0].Outputs[?OutputKey=='BackendRepositoryUri'].OutputValue" \
  --output text)"

FRONTEND_REPO="$(aws cloudformation describe-stacks \
  --region "$REGION" \
  --stack-name "$BASE_STACK_NAME" \
  --query "Stacks[0].Outputs[?OutputKey=='FrontendRepositoryUri'].OutputValue" \
  --output text)"

aws ecr get-login-password --region "$REGION" \
  | docker login --username AWS --password-stdin "${ACCOUNT_ID}.dkr.ecr.${REGION}.amazonaws.com"

docker build --platform linux/amd64 -t "${BACKEND_REPO}:${IMAGE_TAG}" ./backend
docker push "${BACKEND_REPO}:${IMAGE_TAG}"

docker build --platform linux/amd64 -f frontend/Dockerfile.aws -t "${FRONTEND_REPO}:${IMAGE_TAG}" ./frontend
docker push "${FRONTEND_REPO}:${IMAGE_TAG}"

cat <<EOF
BACKEND_IMAGE_URI=${BACKEND_REPO}:${IMAGE_TAG}
FRONTEND_IMAGE_URI=${FRONTEND_REPO}:${IMAGE_TAG}
EOF
