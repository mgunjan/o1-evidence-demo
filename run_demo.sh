#!/bin/bash
# Build the NETCONF target and run the test pack. Requires Docker (Docker Desktop on macOS is fine).
set -e
cd "$(dirname "$0")"
docker build -f docker/Dockerfile -t o1-evidence-demo .
mkdir -p results
docker run --rm -v "$PWD/results:/demo/results" o1-evidence-demo python3 o1demo.py "$@"
