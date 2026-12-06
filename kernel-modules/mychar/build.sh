#!/usr/bin/env bash
# 编译 mychar.ko（容器内）和用户态测试程序（宿主机交叉工具链）
#
# 用法：
#   ./build.sh          编译
#   ./build.sh clean    清理
set -euo pipefail

TARGET="${1:-build}"
case "$TARGET" in
	clean) MAKE_TARGET=clean ;;
	build) MAKE_TARGET=all ;;
	*)
		echo "用法：$0 [build|clean]" >&2
		exit 1
		;;
esac

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
SDK="$ROOT/sdk/rk3506_linux6.1_sdk_v1.2.0_evb"
IMAGE="${IMAGE:-rk3506-sdk:ubuntu22.04}"
TC="$SDK/prebuilts/gcc/linux-x86/arm/gcc-arm-10.3-2021.07-x86_64-arm-none-linux-gnueabihf/bin/arm-none-linux-gnueabihf-"

if ! docker info >/dev/null 2>&1; then
	echo "无法访问 Docker。重新登录，或用：sg docker -c '$0'" >&2
	exit 1
fi

docker run --rm \
	-v "$SDK":/home/rk/sdk \
	-v "$ROOT":/home/rk/work \
	-w /home/rk/work/kernel-modules/mychar \
	-e MAKE_TARGET="$MAKE_TARGET" \
	"$IMAGE" \
	bash -lc 'make KDIR=/home/rk/sdk/kernel-6.1 CROSS_COMPILE=/home/rk/sdk/prebuilts/gcc/linux-x86/arm/gcc-arm-10.3-2021.07-x86_64-arm-none-linux-gnueabihf/bin/arm-none-linux-gnueabihf- $MAKE_TARGET'

if [ "$TARGET" = clean ]; then
	rm -f "$HERE/test/mychar_test"
	echo "清理完成。"
	exit 0
fi

"${TC}gcc" -O2 -Wall -Wextra -o "$HERE/test/mychar_test" \
	"$HERE/test/mychar_test.c"

echo
echo "编译完成："
ls -lh "$HERE/mychar.ko" "$HERE/test/mychar_test"
file "$HERE/mychar.ko" "$HERE/test/mychar_test"
