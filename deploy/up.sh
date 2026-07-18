#!/usr/bin/env bash
# Start AgentOS control plane (no compose plugin required).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NETWORK="${AGENTOS_NETWORK:-agentos}"

if docker info >/dev/null 2>&1; then
  CTR=docker
elif podman info >/dev/null 2>&1; then
  CTR=podman
else
  echo "Error: neither Docker daemon nor Podman is available." >&2
  exit 1
fi

echo "Using container runtime: $CTR"
$CTR network inspect "$NETWORK" >/dev/null 2>&1 || $CTR network create "$NETWORK"

echo "==> Building control plane..."
$CTR build -t agentos-control -f "$ROOT/deploy/Dockerfile.control" "$ROOT"

echo "==> Starting control plane..."
$CTR rm -f agentos-control 2>/dev/null || true
$CTR run -d --name agentos-control --network "$NETWORK" \
  -p 8090:8090 \
  agentos-control

echo "==> Waiting for control plane..."
for i in $(seq 1 20); do
  if curl -sf http://localhost:8090/health >/dev/null 2>&1; then
    echo "Control plane ready at http://localhost:8090"
    break
  fi
  sleep 2
done

echo "Run: make bootstrap  # load sample apps"
