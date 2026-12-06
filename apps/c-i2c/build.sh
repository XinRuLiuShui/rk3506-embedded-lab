#!/usr/bin/env bash
# 用 SDK 自带交叉工具链编译 c-i2c
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
SDK="$ROOT/sdk/rk3506_linux6.1_sdk_v1.2.0_evb"
TC="$SDK/prebuilts/gcc/linux-x86/arm/gcc-arm-10.3-2021.07-x86_64-arm-none-linux-gnueabihf/bin/arm-none-linux-gnueabihf-"

"${TC}gcc" -O2 -Wall -Wextra -o "$HERE/c-i2c" "$HERE/c-i2c.c"

echo
echo "编译完成：$HERE/c-i2c"
file "$HERE/c-i2c"
