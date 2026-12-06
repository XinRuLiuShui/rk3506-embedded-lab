#!/usr/bin/env bash
# 备份一份“能启动”的固件 + 烧写步骤
set -euo pipefail

ROOT=/home/cien/projects/embedded/rk3506
SDK=$ROOT/sdk/rk3506_linux6.1_sdk_v1.2.0_evb
DEST=$ROOT/backups/known-good-$(date +%Y%m%d-%H%M)

mkdir -p "$DEST"

cd "$SDK/output/firmware"
cp -L update.img parameter.txt MiniLoaderAll.bin uboot.img boot.img \
      recovery.img rootfs.img oem.img userdata.img "$DEST"/

cp "$SDK/device/rockchip/rk3506/rockchip_rk3506_g_evb_nand_defconfig" "$DEST"/
cp "$SDK/output/.config" "$DEST/config" 2>/dev/null || true
cp "$ROOT/GUIDE.md" "$DEST"/ 2>/dev/null || true

# 板级定制：设备树与 rootfs overlay
cp -a "$SDK/buildroot/board/vanxoak/hd_rk3506g_evb_nand/fs-overlay" "$DEST"/
cp -a "$SDK/kernel-6.1/arch/arm/boot/dts/vanxoak-hd-rk3506g-evb-nand-v1.dts" \
      "$SDK/kernel-6.1/arch/arm/boot/dts/vanxoak-hd-rk3506-evb-v1.dtsi" "$DEST"/

cat > "$DEST/FLASH.txt" <<'EOF'
RK3506 NAND 烧写步骤（备份于可用状态）

1. 板子进入 MaskROM：按住 MASKROM/RECOVERY 键上电/插 USB；或串口 U-Boot 下执行 rbrom。

2. 在宿主机/容器确认设备：
   T=./tools/linux/Linux_Upgrade_Tool/Linux_Upgrade_Tool/upgrade_tool
   sudo $T ld

3. 完整烧写：
   sudo $T uf update.img

4. 如果启动时报 UBI attach 失败（bad image sequence number）：
   在 U-Boot 命令行执行：
       mtd erase spi-nand0 0x3500000 0xa000000
       rbrom
   然后重新执行：
       sudo $T uf update.img

5. 串口 115200 观察启动，成功标志：
   ubi0: attached mtd5 (name "rootfs", size 160 MiB)
EOF

cd "$DEST"
find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS

echo "Backup created: $DEST"
ls -lh "$DEST"
