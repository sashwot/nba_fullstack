#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
cd "$REPO_ROOT"

APP_NAME="${APP_NAME:-nba-fullstack}"
ENVIRONMENT="${ENVIRONMENT:-prod}"
BASE_STACK_NAME="${BASE_STACK_NAME:-${APP_NAME}-base}"
APP_STACK_NAME="${APP_STACK_NAME:-${APP_NAME}-app}"
REGION="${AWS_REGION:-us-east-1}"

: "${BACKEND_IMAGE_URI:?Set BACKEND_IMAGE_URI before running deploy-app.sh}"
: "${FRONTEND_IMAGE_URI:?Set FRONTEND_IMAGE_URI before running deploy-app.sh}"
: "${FRONTEND_URL:?Set FRONTEND_URL, for example http://your-alb-dns-name}"

aws cloudformation deploy \
  --region "$REGION" \
  --stack-name "$APP_STACK_NAME" \
  --template-file AWS/cloudformation/app.yml \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides \
    AppName="$APP_NAME" \
    Environment="$ENVIRONMENT" \
    BaseStackName="$BASE_STACK_NAME" \
    FrontendImageUri="$FRONTEND_IMAGE_URI" \
    BackendImageUri="$BACKEND_IMAGE_URI" \
    FrontendUrl="$FRONTEND_URL"

aws cloudformation describe-stacks \
  --region "$REGION" \
  --stack-name "$APP_STACK_NAME" \
  --query "Stacks[0].Outputs"
