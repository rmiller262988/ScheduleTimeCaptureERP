#!/usr/bin/env bash
set -euo pipefail

# Usage:
#   ./deploy_to_acr_and_containerapp.sh <resource-group> <location> <acr-name> <image-name> <image-tag>
# Example:
#   ./deploy_to_acr_and_containerapp.sh rg-workforce eastus workforceacr workforce-api v1

if [[ $# -lt 5 ]]; then
  echo "Usage: $0 <resource-group> <location> <acr-name> <image-name> <image-tag>"
  exit 1
fi

RESOURCE_GROUP="$1"
LOCATION="$2"
ACR_NAME="$3"
IMAGE_NAME="$4"
IMAGE_TAG="$5"

echo "Ensuring resource group exists: ${RESOURCE_GROUP}"
az group create --name "${RESOURCE_GROUP}" --location "${LOCATION}" >/dev/null

echo "Deploying ACR via Bicep"
az deployment group create \
  --resource-group "${RESOURCE_GROUP}" \
  --template-file "./acr.bicep" \
  --parameters acrName="${ACR_NAME}" location="${LOCATION}" >/dev/null

echo "Building and pushing image to ACR: ${ACR_NAME}.azurecr.io/${IMAGE_NAME}:${IMAGE_TAG}"
az acr build \
  --registry "${ACR_NAME}" \
  --image "${IMAGE_NAME}:${IMAGE_TAG}" \
  .

echo "Deploying Container App via Bicep"
az deployment group create \
  --resource-group "${RESOURCE_GROUP}" \
  --template-file "./containerapp.bicep" \
  --parameters \
    location="${LOCATION}" \
    acrName="${ACR_NAME}" \
    imageName="${IMAGE_NAME}" \
    imageTag="${IMAGE_TAG}"

echo "Deployment completed."
