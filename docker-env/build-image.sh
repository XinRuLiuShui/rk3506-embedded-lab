#!/usr/bin/env bash
# Build the Ubuntu 22.04 SDK build image.
set -euo pipefail

cd "$(dirname "$(readlink -f "$0")")"
IMAGE="${IMAGE:-rk3506-sdk:ubuntu22.04}"

if ! docker info >/dev/null 2>&1; then
    echo "Cannot talk to the Docker daemon." >&2
    echo "Re-login, or run: sg docker -c './build-image.sh'" >&2
    exit 1
fi

# Use the passwd entry, not `id -g`: with `sg docker -c`, sg makes the
# docker group the primary group and `id -g` would report the wrong GID.
USER_UID="$(id -u)"
USER_GID="$(getent passwd "$(id -un)" | cut -d: -f4)"

docker build \
    --build-arg USER_UID="$USER_UID" \
    --build-arg USER_GID="$USER_GID" \
    -t "$IMAGE" \
    .

echo "Built image: $IMAGE"
