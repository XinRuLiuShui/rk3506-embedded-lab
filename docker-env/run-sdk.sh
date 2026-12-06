#!/usr/bin/env bash
# Start an interactive shell inside the SDK build container.
#
# Usage:
#   ./run-sdk.sh                 # interactive shell in the SDK root
#   ./run-sdk.sh ./build.sh -h   # run a single command in the container
#
# Notes:
#   --privileged + /dev/bus/usb passthrough are for flashing tools
#   (upgrade_tool / rkdeveloptool) and loop-device based image work.
set -euo pipefail

SDK_DIR="${SDK_DIR:-/home/cien/projects/embedded/rk3506/sdk/rk3506_linux6.1_sdk_v1.2.0_evb}"
IMAGE="${IMAGE:-rk3506-sdk:ubuntu22.04}"
CONTAINER="${CONTAINER:-rk3506-dev}"

if ! docker info >/dev/null 2>&1; then
    echo "Cannot talk to the Docker daemon." >&2
    echo "Re-login, or run: sg docker -c './run-sdk.sh'" >&2
    exit 1
fi

exec docker run --rm -it \
    --name "$CONTAINER" \
    --hostname rk3506-sdk \
    --add-host rk3506-sdk:127.0.1.1 \
    --privileged \
    --network host \
    -v /dev/bus/usb:/dev/bus/usb \
    -v "$SDK_DIR":/home/rk/sdk \
    -w /home/rk/sdk \
    -e TERM="${TERM:-xterm-256color}" \
    "$IMAGE" \
    "${@:-/bin/bash}"
