#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
cd "$REPO_ROOT"

APP_NAME="${APP_NAME:-nba-fullstack}"
ENVIRONMENT="${ENVIRONMENT:-prod}"
STACK_NAME="${BASE_STACK_NAME:-${APP_NAME}-base}"
REGION="${AWS_REGION:-us-east-1}"

aws cloudformation deploy \
  --region "$REGION" \
  --stack-name "$STACK_NAME" \
  --template-file AWS/cloudformation/base.yml \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides \
    AppName="$APP_NAME" \
    Environment="$ENVIRONMENT"

aws cloudformation describe-stacks \
  --region "$REGION" \
  --stack-name "$STACK_NAME" \
  --query "Stacks[0].Outputs"
