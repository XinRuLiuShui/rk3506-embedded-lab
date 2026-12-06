#!/usr/bin/env bash
# 在 Ubuntu 22.04 容器里编译 hello.ko
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
SDK="$ROOT/sdk/rk3506_linux6.1_sdk_v1.2.0_evb"
IMAGE="${IMAGE:-rk3506-sdk:ubuntu22.04}"

if [ ! -d "$SDK/kernel-6.1" ]; then
    echo "找不到内核源码：$SDK/kernel-6.1" >&2
    exit 1
fi

if ! docker info >/dev/null 2>&1; then
    echo "无法访问 Docker。重新登录，或用：sg docker -c '$0'" >&2
    exit 1
fi

docker run --rm \
    -v "$SDK":/home/rk/sdk \
    -v "$ROOT":/home/rk/work \
    -w /home/rk/work/kernel-modules/hello \
    "$IMAGE" \
    bash -lc 'make KDIR=/home/rk/sdk/kernel-6.1 CROSS_COMPILE=/home/rk/sdk/prebuilts/gcc/linux-x86/arm/gcc-arm-10.3-2021.07-x86_64-arm-none-linux-gnueabihf/bin/arm-none-linux-gnueabihf-'

echo
echo "编译完成：$HERE/hello.ko"
file "$HERE/hello.ko" 2>/dev/null || true
