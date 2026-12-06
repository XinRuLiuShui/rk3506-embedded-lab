#!/usr/bin/env bash
# Build the RK3506 SDK in the container, logging outside the SDK tree.
#
# Usage:
#   ./build-sdk.sh                                  # NAND defconfig + full build
#   DEFCONFIG=rockchip_rk3506_g_evb_sd_defconfig ./build-sdk.sh
#   SKIP_CONFIG=1 ./build-sdk.sh                    # full build with existing .config
#
# Env:
#   SDK_DIR   SDK source path      (default: Vanxoak RK3506 SDK)
#   IMAGE     docker image         (default: rk3506-sdk:ubuntu22.04)
#   DEFCONFIG board defconfig      (default: rockchip_rk3506_g_evb_nand_defconfig)
#   JOBS      parallel jobs        (default: 4)
#   LOG_DIR   log directory        (default: <workspace>/build-logs)
set -euo pipefail

SDK_DIR="${SDK_DIR:-/home/cien/projects/embedded/rk3506/sdk/rk3506_linux6.1_sdk_v1.2.0_evb}"
IMAGE="${IMAGE:-rk3506-sdk:ubuntu22.04}"
DEFCONFIG="${DEFCONFIG:-rockchip_rk3506_g_evb_nand_defconfig}"
JOBS="${JOBS:-4}"
LOG_DIR="${LOG_DIR:-/home/cien/projects/embedded/rk3506/build-logs}"

if ! docker info >/dev/null 2>&1; then
    echo "Cannot talk to the Docker daemon." >&2
    echo "Re-login, or run: sg docker -c './build-sdk.sh'" >&2
    exit 1
fi

mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/build-$(date +%Y%m%d-%H%M%S).log"
echo "Log: $LOG"

if [ "${SKIP_CONFIG:-0}" = 1 ]; then
    BUILD_CMD='./build.sh'
else
    BUILD_CMD="./build.sh $DEFCONFIG && ./build.sh"
fi

docker run --rm --privileged --network host \
    -v "$SDK_DIR":/home/rk/sdk \
    -v "$LOG_DIR":/home/rk/logs \
    -w /home/rk/sdk \
    -e MAKEFLAGS="-j$JOBS" \
    "$IMAGE" bash -lc "$BUILD_CMD" 2>&1 | tee -a "$LOG"
