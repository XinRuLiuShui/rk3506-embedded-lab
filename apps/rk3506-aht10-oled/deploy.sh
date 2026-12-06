#!/bin/sh
#
# deploy.sh —— 在 Debian 编译机上执行，把代码推到板子上
#
# 用法：
#   ./deploy.sh keys            安装 SSH 公钥，之后免密（只需输一次密码）
#   ./deploy.sh push            把 .py 文件拷到板子（单连接）
#   ./deploy.sh test            全链路自检（推荐先跑这个）
#   ./deploy.sh scan            在板子上扫 I2C 总线
#   ./deploy.sh once            只跑一次，画一屏就退出（测接线用）
#   ./deploy.sh run             常驻运行（Ctrl+C 停）
#   ./deploy.sh install         装成开机自启
#   ./deploy.sh uninstall       取消开机自启
#   ./deploy.sh log             看板子上的日志
#
# 板子 IP 默认 192.168.1.10（出厂静态地址，写在 /etc/network/interfaces）。
# 不一样的话可以覆盖：
#   BOARD=root@192.168.1.99 ./deploy.sh push

set -e

BOARD="${BOARD:-root@192.168.1.10}"
DEST="${DEST:-/root/aht10-oled}"
HERE="$(cd "$(dirname "$0")" && pwd)"

FILES="i2cbus.py font5x7.py ssd1306.py aht10.py bh1750.py sgp30.py main.py i2cscan.py selftest.py oled_demo.py multi_sensor.py"

ACTION="${1:-push}"
shift 2>/dev/null || true

case "$ACTION" in

	keys)
		echo "==> 安装 SSH 公钥到 $BOARD（需要输入一次板子密码）"
		SSH_KEY="${SSH_KEY:-$HOME/.ssh/id_ed25519.pub}"
		if [ ! -f "$SSH_KEY" ]; then
			echo "找不到公钥：$SSH_KEY"
			echo "先生成：ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519 -N ''"
			exit 1
		fi
		ssh-copy-id -i "$SSH_KEY" "$BOARD"
		echo "==> 完成。测试：ssh $BOARD true"
		;;

	push)
		echo "==> 推送代码到 $BOARD:$DEST"
		# 一次 SSH 连接完成 mkdir + 传输 + chmod，
		# 不再为每个文件单独开 scp。
		tar -C "$HERE" -cf - $FILES | \
			ssh "$BOARD" "mkdir -p '$DEST' && tar -xf - -C '$DEST' && chmod +x '$DEST'/*.py"
		echo "==> 完成，共 $(( $(echo $FILES | wc -w) )) 个文件"
		;;

	test)
		echo "==> 在板子上做全链路自检"
		ssh -t "$BOARD" "cd $DEST && python3 selftest.py $*"
		;;

	scan)
		echo "==> 在板子上扫描 I2C 总线"
		ssh -t "$BOARD" "cd $DEST && python3 i2cscan.py $*"
		;;

	once)
		echo "==> 在板子上跑一次（画一屏就退出）"
		ssh -t "$BOARD" "cd $DEST && python3 main.py --once"
		;;

	run)
		echo "==> 在板子上常驻运行，Ctrl+C 停止"
		ssh -t "$BOARD" "cd $DEST && python3 main.py"
		;;

	install)
		echo "==> 安装开机自启"
		scp -q "$HERE/S99aht10oled" "$BOARD:/etc/init.d/S99aht10oled"
		ssh "$BOARD" "chmod +x /etc/init.d/S99aht10oled && /etc/init.d/S99aht10oled start"
		;;

	uninstall)
		echo "==> 取消开机自启"
		ssh "$BOARD" "/etc/init.d/S99aht10oled stop; rm -f /etc/init.d/S99aht10oled"
		;;

	log)
		ssh "$BOARD" "tail -n 40 /var/log/aht10oled.log"
		;;

	*)
		sed -n '2,25p' "$0" | sed 's/^# \{0,1\}//'
		exit 1
		;;
esac