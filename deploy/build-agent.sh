#!/usr/bin/env bash
# Build a custom agent image. Usage: ./deploy/build-agent.sh reverse
set -euo pipefail

AGENT="${1:?Usage: build-agent.sh <agent-name>  e.g. reverse, echo}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TAG="agentos-${AGENT}:1.0.0"
DOCKERFILE="$ROOT/templates/examples/$AGENT/Dockerfile"

if [[ ! -f "$DOCKERFILE" ]]; then
  echo "No Dockerfile at $DOCKERFILE" >&2
  exit 1
fi

if docker info >/dev/null 2>&1; then
  CTR=docker
elif podman info >/dev/null 2>&1; then
  CTR=podman
else
  echo "Need docker or podman" >&2
  exit 1
fi

echo "Building $TAG ..."
$CTR build -t "$TAG" -f "$DOCKERFILE" "$ROOT"
echo "Done. Register manifest at http://localhost:8090 then Deploy."
