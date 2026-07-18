#!/usr/bin/env bash
# Stop AgentOS stack started by deploy/up.sh
set -euo pipefail

if docker info >/dev/null 2>&1; then
  CTR=docker
elif podman info >/dev/null 2>&1; then
  CTR=podman
else
  echo "No container runtime available."
  exit 1
fi

$CTR rm -f agentos-control 2>/dev/null || true
echo "Stack stopped."
