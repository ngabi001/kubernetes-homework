#!/usr/bin/env bash
# Installs the release if it does not exist, upgrades it otherwise.
set -euo pipefail
cd "$(dirname "$0")"

RELEASE="webapp"
NAMESPACE="${NAMESPACE:-aqvi9s}"
CHART="./helm/webapp"

if ! command -v helm >/dev/null 2>&1; then
  echo "ERROR: Helm is not installed: https://helm.sh/docs/intro/install/" >&2
  exit 1
fi

# nginx/ is the source of the page and the config; a chart can only read its own files.
mkdir -p "$CHART/files"
cp nginx/nginx.conf nginx/index.html "$CHART/files/"

helm upgrade --install "$RELEASE" "$CHART" \
  --namespace "$NAMESPACE" --create-namespace \
  --wait --timeout 5m "$@"

helm status "$RELEASE" --namespace "$NAMESPACE"
