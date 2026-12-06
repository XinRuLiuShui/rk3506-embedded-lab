# RK3506 嵌入式 Linux 开发环境与烧写指南

> 适用项目：万象奥科 HD-RK3506-EVB（NAND 版）  
> 编写日期：2026-11-21  
> 对应 SDK：`rk3506_linux6.1_sdk_v1.2.0_evb_all_20260722`（Linux 6.1.118）  
> 状态：环境、编译、烧写、启动均已验证通过

---

## 0. 速查（TL;DR）

```bash
# 进入编译容器
cd /home/cien/projects/embedded/rk3506/docker-env
./run-sdk.sh

# 全量编译（NAND 版，日志在 ../build-logs/）
./build-sdk.sh

# 烧写：板子进 MaskROM 后
cd /home/cien/projects/embedded/rk3506/sdk/rk3506_linux6.1_sdk_v1.2.0_evb
T=./tools/linux/Linux_Upgrade_Tool/Linux_Upgrade_Tool/upgrade_tool
sudo $T ld                                  # 确认 Mode=Maskrom
sudo $T uf output/firmware/update.img       # 完整烧写

# 换过 UBI rootfs 后，先擦 rootfs 再烧，避免 UBI image_seq 冲突
# （在 U-Boot 命令行执行）
#   mtd erase spi-nand0 0x3500000 0xa000000
#   rbrom
```

---

## 1. 环境概况

| 项目 | 内容 |
| --- | --- |
| 宿主机 | Debian 13 (trixie)，内核 6.12，x86_64，8 核，7.7G 内存 |
| 容器 | Ubuntu 22.04 (jammy)，镜像 `rk3506-sdk:ubuntu22.04`（约 1.39G） |
| Docker | Debian `docker.io` 26.1.5，数据目录 `/home/cien/.local/share/docker` |
| SDK 路径 | `/home/cien/projects/embedded/rk3506/sdk/rk3506_linux6.1_sdk_v1.2.0_evb` |
| SDK 大小 | 压缩包 9.6G，解压后约 15G |
| 开发板 | 万象奥科 HD-RK3506-EVB，RK3506G，128MB DDR，256MB FMSH SPI NAND |
| 根文件系统 | Buildroot，UBIFS（`root=ubi0:rootfs`，`ubi.mtd=5`） |
| 调试串口 | UART0，**115200 8N1** |
| 网络 | `eth0=192.168.1.10/24`，`eth1=192.168.1.12/24`，SSH 已开启 |
| 登录 | `root` / `root`（串口 console 直接是 `/bin/sh`，通常无需登录） |
| 正确 defconfig | `rockchip_rk3506_g_evb_nand_defconfig` |

---

## 2. 目录结构

```text
/home/cien/projects/embedded/rk3506/
├── rk3506_linux6.1_sdk_v1.2.0_evb_all_20260722.tar.gz   # 厂商 SDK 压缩包（9.6G）
├── sdk/
│   └── rk3506_linux6.1_sdk_v1.2.0_evb/                  # 解压后的 SDK（约 15G）
│       ├── build.sh
│       ├── buildroot/
│       ├── kernel-6.1/
│       ├── u-boot/
│       ├── device/rockchip/rk3506/
│       ├── prebuilts/
│       ├── tools/linux/Linux_Upgrade_Tool/
│       └── output/                                      # 编译产物
├── docker-env/                                          # Docker 开发环境
│   ├── Dockerfile                                       # Ubuntu 22.04 编译镜像
│   ├── setup-docker.sh                                  # 宿主机 Docker 安装/配置
│   ├── build-image.sh                                   # 构建镜像
│   ├── run-sdk.sh                                       # 进入编译容器
│   ├── build-sdk.sh                                     # 非交互全量编译
│   └── README.md
├── build-logs/                                          # 每次编译的控制台日志
└── GUIDE.md                                             # 本文档
```

---

## 3. 为什么用 Docker

SDK 官方推荐 Ubuntu 22.04 编译环境，而宿主机是 Debian 13。直接用宿主机会遇到：

- 软件包版本/名称差异（python2、libncurses、gcc-multilib 等）
- 构建依赖污染宿主系统
- 不同机器复现困难

Rockchip 官方文档本身提供了 Dockerfile 参考（见 `docs/en/Linux/Docker/Rockchip_Developer_Guide_Linux_Docker_Deploy_EN.pdf`），因此采用“Ubuntu 22.04 容器 + SDK bind mount”的方案：

- 宿主机只负责 Docker 和串口/烧写
- 容器内提供与官方一致的编译环境
- SDK 目录以 bind mount 挂载，产物直接落在宿主机
- 容器用户 UID/GID 与宿主一致（1000:1000），不会产生 root 属主文件

---

## 4. 宿主机 Docker 安装与配置

### 4.1 安装

```bash
sudo bash /home/cien/projects/embedded/rk3506/docker-env/setup-docker.sh
```

脚本完成：

1. `apt-get install docker.io`（使用 Debian 源，版本 26.1.5）
2. 写 `/etc/docker/daemon.json`
3. `systemctl enable --now docker`
4. 把当前用户加入 `docker` 组

### 4.2 关键配置

`/etc/docker/daemon.json`：

```json
{
  "data-root": "/home/cien/.local/share/docker",
  "registry-mirrors": [
    "https://docker.m.daocloud.io",
    "https://docker.1ms.run"
  ],
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "50m",
    "max-file": "3"
  }
}
```

两个配置的原因：

| 配置 | 原因 |
| --- | --- |
| `data-root` 放到 `/home` | 根分区只有约 8.6G 可用，`/home` 有 176G。不迁移的话，镜像 + 构建缓存很快占满根分区 |
| `registry-mirrors` | 直连 `registry-1.docker.io` 超时（15s 无响应），实测 `docker.m.daocloud.io`、`docker.1ms.run` 可用 |

验证：

```bash
docker info --format '{{.ServerVersion}} | {{.Driver}} | {{.DockerRootDir}}'
# 26.1.5+dfsg1 | overlay2 | /home/cien/.local/share/docker
```

### 4.3 权限

安装后当前 shell 还没有 `docker` 组权限，三种处理方式：

```bash
# 方式一：重新登录（最干净）
# 方式二：当前终端切换组
newgrp docker
# 方式三：临时用 sg 执行
sg docker -c 'docker ps'
```

验证：

```bash
id | grep docker
```

---

## 5. 构建 Ubuntu 22.04 编译镜像

### 5.1 Dockerfile 设计

文件：`docker-env/Dockerfile`

关键点：

| 设计 | 说明 |
| --- | --- |
| `FROM ubuntu:22.04` | 与 Rockchip 官方验证环境一致 |
| apt 源用清华 **HTTP** | Ubuntu 基础镜像里没有 `ca-certificates`，首次 apt 用 HTTPS 会证书校验失败 |
| `dpkg --add-architecture i386` | 支持 32 位宿主工具/预编译二进制 |
| 编译依赖 | 按官方 Dockerfile + Quick Start 依赖清单补齐 |
| 创建 `rk` 用户 UID/GID = 宿主 1000 | bind mount 里的文件属主保持 `cien:cien` |
| `sudo` 免密 | 容器内烧写/挂载需要 |
| `git config --system --add safe.directory '*'` | 避免 SDK 内 git 仓库的 “dubious ownership” 报错 |

主要软件包（完整列表见 Dockerfile）：

```text
build-essential gcc-multilib g++-multilib make cmake pkg-config
bison flex gawk bc bzip2 xz-utils zstd lz4 lzop cpio rsync
device-tree-compiler mtools dosfstools e2fsprogs
libssl-dev libelf-dev libncurses-dev libmpc-dev libgmp-dev
python3 python2 python-is-python3 python3-pip python3-setuptools
qemu-user-static binfmt-support live-build repo
expect expect-dev fakeroot patchelf chrpath diffstat
git ssh curl wget vim minicom picocom strace socat
```

### 5.2 构建镜像

```bash
cd /home/cien/projects/embedded/rk3506/docker-env
sg docker -c './build-image.sh'      # 或重新登录后直接 ./build-image.sh
```

`build-image.sh` 会根据宿主 passwd 读取真实 UID/GID：

```bash
USER_UID="$(id -u)"
USER_GID="$(getent passwd "$(id -un)" | cut -d: -f4)"
docker build --build-arg USER_UID="$USER_UID" --build-arg USER_GID="$USER_GID" \
    -t rk3506-sdk:ubuntu22.04 .
```

### 5.3 验证镜像

```bash
sg docker -c 'docker run --rm --entrypoint id rk3506-sdk:ubuntu22.04'
# uid=1000(rk) gid=1000(rk)

sg docker -c 'docker run --rm rk3506-sdk:ubuntu22.04 bash -lc "
  gcc --version | head -1
  make --version | head -1
  python3 --version
  python2 --version
  dtc --version
  repo --version | head -1
"'
```

预期：

```text
gcc (Ubuntu 11.4.0-1ubuntu1~22.04.3) 11.4.0
GNU Make 4.3
Python 3.10.12
Python 2.7.18
Version: DTC 1.6.1
repo version v2.18
```

32 位编译能力验证：

```bash
sg docker -c 'docker run --rm rk3506-sdk:ubuntu22.04 bash -lc "
  echo \"int main(){return 0;}\" > /tmp/t.c
  gcc -m32 /tmp/t.c -o /tmp/t32 && file /tmp/t32
"'
# ELF 32-bit LSB pie executable, Intel 80386
```

### 5.4 构建过程中遇到的问题与解决

| 问题 | 现象 | 原因 | 解决 |
| --- | --- | --- | --- |
| apt 源证书失败 | `Certificate verification failed: The certificate is NOT trusted` | 基础镜像没有 `ca-certificates`，HTTPS 源无法校验 | `sources.list` 全部改成 `http://`，安装 ca-certificates 后再无问题 |
| 容器 GID 错误 | 镜像内 `rk` 的 gid 是 115 而不是 1000 | `sg docker -c` 会把主组切成 `docker`（gid 115），脚本里 `id -g` 取错 | `build-image.sh` 改为 `getent passwd "$(id -un)" \| cut -d: -f4` |
| sudo 主机名告警 | `sudo: unable to resolve host rk3506-sdk` | 容器 `/etc/hosts` 缺少主机名 | `run-sdk.sh` 增加 `--add-host rk3506-sdk:127.0.1.1`（旧容器内出现该告警可忽略） |
| Docker Hub 超时 | `pull ubuntu:22.04` 卡住 | 直连 registry 被墙/超时 | 配置 daemon.json 的 registry-mirrors，实测 daocloud/1ms 可用 |
| 根分区空间不足 | 根分区只剩 8.6G | 镜像/缓存默认在 `/var/lib/docker` | data-root 迁移到 `/home/cien/.local/share/docker` |

---

## 6. 使用编译容器

### 6.1 交互式

```bash
cd /home/cien/projects/embedded/rk3506/docker-env
./run-sdk.sh
# 进入后：
# rk@rk3506-sdk:~/sdk$
```

`run-sdk.sh` 的关键参数：

```bash
docker run --rm -it \
  --name rk3506-dev \
  --hostname rk3506-sdk \
  --add-host rk3506-sdk:127.0.1.1 \
  --privileged \
  --network host \
  -v /dev/bus/usb:/dev/bus/usb \
  -v "$SDK_DIR:/home/rk/sdk" \
  -w /home/rk/sdk \
  rk3506-sdk:ubuntu22.04
```

| 参数 | 作用 |
| --- | --- |
| `--privileged` | 烧写、loop 设备、内核镜像处理需要 |
| `-v /dev/bus/usb:/dev/bus/usb` | USB 透传，MaskROM / upgrade_tool 使用 |
| `--network host` | 避免构建时网络/代理问题 |
| `-v SDK:/home/rk/sdk` | SDK 直接挂载，产物落在宿主 |
| `--rm` | 退出即删除容器，保持干净 |

> 容器内 `sudo` 已配免密，烧写工具/设备节点需要时直接 `sudo`。

### 6.2 非交互全量编译

```bash
cd /home/cien/projects/embedded/rk3506/docker-env

# 默认：NAND defconfig + 全量编译，-j4，日志写到 ../build-logs/
./build-sdk.sh

# 指定板型/并行度
DEFCONFIG=rockchip_rk3506_g_evb_sd_defconfig JOBS=6 ./build-sdk.sh

# 已经配置好，只做全量编译
SKIP_CONFIG=1 ./build-sdk.sh
```

日志位置：

- `build-logs/build-YYYYMMDD-HHMMSS.log`（控制台完整输出）
- SDK 内 `output/log/sessions/<时间>/`（SDK 自己的分阶段日志）

---

## 7. SDK 编译

### 7.1 defconfig 选择

这套是万象奥科定制 SDK，**真正适配这块板子的只有两个**：

| defconfig | 存储/根文件系统 | 说明 |
| --- | --- | --- |
| `rockchip_rk3506_g_evb_nand_defconfig` | SPI NAND + UBIFS | **本项目使用** |
| `rockchip_rk3506_g_evb_sd_defconfig` | SD 卡 + ext4 | SD 启动版 |

其余 defconfig 是 Rockchip 官方 EVB 参考，未针对万象奥科硬件适配（WiFi 型号、DTS、overlay 都不同），不要直接用在你的板子上：

| defconfig | 用途 |
| --- | --- |
| `rockchip_rk3506_g_evb1_defconfig` | Rockchip RK3506G EVB1，Linux |
| `rockchip_rk3506_b_evb1_defconfig` | RK3506B BGA EVB1，Linux |
| `rockchip_rk3506_g_evb2_defconfig` | RK3506G EVB2 |
| `rockchip_rk3506_g_demo_defconfig` | RK3506G DEMO 显示控制板 |
| `rockchip_rk3502_robot_defconfig` | RK3502G 机器人板 |
| `..._g_evb1_amp_defconfig` | CPU0~1 Linux + CPU2 RT-Thread |
| `..._g_evb1_mcu_defconfig` | CPU0~1 Linux + M0 裸核 HAL |
| `..._g_evb1_smp_defconfig` | 3×A7 全跑 RT-Thread（无 Linux） |

### 7.2 构建命令

```bash
cd /home/cien/projects/embedded/rk3506/docker-env
./run-sdk.sh

# 容器内
cd /home/rk/sdk
export MAKEFLAGS=-j4        # 内存有限，4 线程较稳
./build.sh rockchip_rk3506_g_evb_nand_defconfig
./build.sh
```

首次全量编译约 **5 小时**（8 核机器，`-j4`），主要包括 U-Boot、OP-TEE、Kernel 6.1、Buildroot、固件打包。

为什么用 `-j4`：宿主机共 7.7G 内存，编译时桌面环境已占约 4G，可用约 3.6G；`-j8` 有 OOM 风险，`-j4` 更稳。

### 7.3 产物

```text
output/firmware/
├── update.img           141M   完整升级固件（本次 MD5: cdac432eecacaa68c3f14b35f48105bc）
├── boot.img             4.7M
├── rootfs.img           100M   UBIFS
├── recovery.img          15M
├── oem.img              6.4M
├── userdata.img          11M
├── uboot.img            4.0M
├── MiniLoaderAll.bin    271K
└── parameter.txt
```

### 7.4 构建相关说明

- 两个万象奥科 defconfig 里有一行 `RK_BOOT_FIT_ITS_NAME=zboot.its"`（多一个引号），实测 Kconfig 会规范成 `zboot.its`，**不影响编译**
- `device/rockchip/common/scripts/check-sdk.sh` 会检查：
  - 当前用户必须是 SDK 目录所有者（本环境 UID 1000 一致）
  - SDK 所在文件系统必须是 ext4/f2fs/btrfs（本环境 `/home` 是 ext4）
- 第一次编译 Buildroot 可能需要下载软件包；SDK 自带 `buildroot/dl` 缓存约 724M

---

## 8. 烧写系统

### 8.1 硬件准备

| 项目 | 说明 |
| --- | --- |
| USB 口 | 板子的 **USB2.0 OTG0 Type-C** 口（DTS 中 `usb20_otg0 dr_mode="peripheral"`），通常标 `USB_OTG`/`OTG`/`DEBUG` |
| USB 线 | 必须是数据线 |
| 供电 | Type-C 5V/1A 即可（手机充电器可用，详见 8.7） |
| 串口 | UART0，115200 8N1，强烈建议接上用于看日志 |

### 8.2 进入烧写模式

**方式 A：硬件按键（推荐）**

1. 断开电源
2. 按住 `MASKROM` / `RECOVERY` / `UPDATE` 键（或短接对应焊盘）
3. 插入 USB 到 PC（或上电），保持 2~3 秒后松开

**方式 B：串口 + U-Boot**

U-Boot 倒计时按 `Ctrl+C` 停下，然后任选：

```text
download        # 进入 rockusb；NAND 启动时会自动转 bootrom/MaskROM
rbrom           # 直接重启进 MaskROM
```

**方式 C：系统内 `reboot loader`**

本 SDK 内核未看到对应支持，不推荐依赖。

### 8.3 确认设备

```bash
cd /home/cien/projects/embedded/rk3506/sdk/rk3506_linux6.1_sdk_v1.2.0_evb
T=./tools/linux/Linux_Upgrade_Tool/Linux_Upgrade_Tool/upgrade_tool
sudo $T ld
```

正常输出：

```text
DevNo=1 Vid=0x2207,Pid=0x350f,LocationID=... Mode=Maskrom
```

也可以在宿主/容器里 `lsusb | grep 2207` 辅助确认。

### 8.4 完整烧写

```bash
sudo $T uf output/firmware/update.img
```

- MaskROM / Loader 模式都支持
- MaskROM 下会自动下载 Boot，不需要先 `db`
- NAND 写入较慢，几分钟内不要拔线/断电
- 成功提示：`Upgrade firmware ok.`，随后自动重启
- 不自动重启可加 `-noreset`

### 8.5 分区单独烧写

日常只改内核/rootfs 时使用。**先烧分区表**：

```bash
# 烧 loader（板子有 SPI NAND + SD 槽，明确指定 SPINAND）
sudo $T ul -noreset output/firmware/MiniLoaderAll.bin SPINAND

# 分区表
sudo $T di -p output/firmware/parameter.txt

# 按需烧写
sudo $T di -u output/firmware/uboot.img
sudo $T di -b output/firmware/boot.img
sudo $T di -r output/firmware/recovery.img
sudo $T di -m output/firmware/misc.img
sudo $T di -rootfs output/firmware/rootfs.img
sudo $T di -oem output/firmware/oem.img
sudo $T di -userdata output/firmware/userdata.img   # 需要保留数据时跳过

# 重启
sudo $T rd
```

注意事项：

- `rootfs`、`oem`、`userdata` 没有内置缩写，按分区名写
- **不要烧 `trust.img`**：本 NAND 分区表没有 trust 分区，SDK 也没有生成该文件
- **不要直接跑 `./rkflash.sh`（默认 `all`）**：脚本里有 `di -trust trust.img`，会因文件不存在失败；`./rkflash.sh tb`（loader+parameter+uboot+boot）可以使用

### 8.6 烧写后验证

串口 115200 观察启动日志，成功挂载 rootfs 的关键行：

```text
ubi0: attaching mtd5
ubi0: attached mtd5 (name "rootfs", size 160 MiB)
UBIFS: mounted UBI device 0, volume 0, name "rootfs"
```

进入系统后：

```bash
cat /proc/cmdline
# 应包含：storagemedia=mtd ... ubi.mtd=5 root=ubi0:rootfs rootfstype=ubifs

cat /proc/mtd
ubinfo -a
df -h
```

### 8.7 供电说明（重要）

这块板子的供电口是 **Type-C 5V**（万象奥科官方文档：接电脑 USB 或 5V/1A 电源），不是 Rockchip 原厂 EVB 的 12V DC：

- 正规 5V 手机充电器可以给板子供电，不会烧板
- 推荐 5V/2A 或 5V/3A，余量更足；电流由板子按需取用，标称电流大不会烧
- PD/QC 快充头在没有协议协商时会保持 5V，不会自动升压
- **不要接 12V 电源**，也不要用可调电源
- 烧写时必须接电脑（Type-C 要传数据），正常独立运行可用充电头
- 上电指示：红灯常亮 = 供电正常，蓝灯闪烁 = 启动完成

---

## 9. 故障案例：UBI 根文件系统挂载失败

这是本项目实际遇到并解决的问题，值得记录。

### 9.1 现象

内核打印到一半 panic：

```text
[    3.494993] ubi0: attaching mtd5
[    3.750470] ubi0 error: ubi_attach: bad image sequence number 72515803 in PEB 764, expected 1388333662
[    3.750898] ubi0 error: ubi_attach_mtd_dev: failed to attach mtd5, error -22
[    3.750964] UBI error: cannot attach mtd5
...
[    3.753768] VFS: Cannot open root device "ubi0:rootfs" or unknown-block(0,0): error -19
[    3.754011] Kernel panic - not syncing: VFS: Unable to mount root fs on unknown-block(0,0)
```

### 9.2 定位过程

1. `printenv bootargs` / `mtd list`：确认 U-Boot 启动参数、SPI NAND 识别正常
2. 内核日志确认分区表正确：

   ```text
   spi-nand spi2.0: FMSH SPI NAND was found.
   spi-nand spi2.0: 256 MiB, block size: 128 KiB, page size: 2048, OOB size: 64
   8 cmdlinepart partitions found on MTD device spi-nand0
   0x000003500000-0x00000d500000 : "rootfs"
   ```

   即 `rootfs = mtd5`，起始 `0x3500000`，大小 `0xa000000`（160MB）。

3. 解析构建出的 `rootfs.ubi`：797 个 PEB 的 `image_seq` 全部一致（`1388333662`），说明**镜像本身没问题**。
4. 日志里 PEB 764 的 `image_seq=672515803`、`ec=2`，是**旧固件残留的 UBI 头**。

### 9.3 根因

- `ubinize` 每次构建都会生成新的随机 `image_seq`
- 烧写工具的擦除路径（`ef`/`uf`）对该块做了跳过（坏块处理），旧 UBI 头没有被覆盖
- UBI attach 要求同一分区内所有有效 PEB 的 `image_seq` 一致，遇到旧头直接报错

### 9.4 解决（已验证有效）

在 U-Boot 命令行按物理地址擦除 rootfs 分区，再重新烧写：

```text
# U-Boot 命令行（上电时 Ctrl+C 停下）
mtd erase spi-nand0 0x3500000 0xa000000
rbrom
```

然后 PC 端：

```bash
sudo $T uf output/firmware/update.img
```

擦除后该块变成 `0xFF`（已擦除），即使烧写时再次被跳过，UBI 也会忽略它，不再因 `image_seq` 冲突失败。

### 9.5 以后如何避免

- 只要换了新的 `rootfs.ubi`（重新编译过 Buildroot/rootfs），就**先擦 rootfs 分区再烧**
- 擦除地址固定（不改分区表时）：
  - 起始 `0x3500000`，大小 `0xa000000`，对应内核 `mtd5`
- 如果修改了 `parameter-evb-nand.txt`，按新布局重新计算偏移/大小
- 保留一份“能启动的 update.img”和本文档中的擦除步骤，出问题可快速恢复

---

## 10. 串口与 SSH

### 10.1 串口（minicom）

接线（3.3V USB-TTL）：

```text
模块 GND  ↔  板子 GND
模块 TX   ↔  板子 RX
模块 RX   ↔  板子 TX
模块 VCC     不接
```

配置：

```bash
sudo minicom -s
# Serial port setup:
#   A  /dev/ttyUSB0
#   E  115200 8N1
#   F  Hardware Flow Control: No
#   G  Software Flow Control: No
# Save setup as dfl → Exit
sudo minicom
```

- 板子控制台是 `/bin/sh` 直接挂在 console 上，按回车通常直接出现 `#`
- 如出现 login：用户名 `root`，密码 `root`
- 退出：`Ctrl+A` 然后 `X`
- 抓日志：`minicom -C ~/boot.log -D /dev/ttyUSB0 -b 115200`

常见问题：

| 现象 | 处理 |
| --- | --- |
| 乱码 | 波特率不对、TX/RX 未交叉、GND 未接 |
| 无输出 | 串口选错、模块没供电、板子没启动 |
| 能看到输出但键盘无反应 | 硬件流控未关闭 |
| `Permission denied` | 用户不在 `dialout` 组，用 `sudo minicom` 或 `sudo usermod -aG dialout cien` |

### 10.2 SSH

```bash
# 宿主机网卡配同网段地址，例如 192.168.1.100/24
sudo ip addr add 192.168.1.100/24 dev <你的网卡>

ping 192.168.1.10
ssh root@192.168.1.10        # 密码 root
```

板子固定 IP：

- `eth0`：192.168.1.10/24
- `eth1`：192.168.1.12/24
- 网关：192.168.1.1

日常推荐 SSH + `scp`，比串口方便。

---

## 11. 日常开发流程

### 11.1 应用开发（最快循环）

```bash
# 宿主机交叉编译（SDK 自带工具链）
TC=/home/cien/projects/embedded/rk3506/sdk/rk3506_linux6.1_sdk_v1.2.0_evb/prebuilts/gcc/linux-x86/arm/gcc-arm-10.3-2021.07-x86_64-arm-none-linux-gnueabihf/bin/arm-none-linux-gnueabihf-
${TC}gcc -O2 -o app app.c

scp app root@192.168.1.10:/tmp/
ssh root@192.168.1.10 /tmp/app
```

### 11.2 只改内核 / 只改 rootfs

```bash
./run-sdk.sh
cd /home/rk/sdk

./build.sh kernel           # 只编内核
./build.sh kernel-modules   # 只编模块
./build.sh buildroot        # 只编 Buildroot
./build.sh firmware         # 重新打包固件
```

对应烧写：

- 只改内核：擦/烧 `boot.img`（必要时 `mtd erase` boot 分区）
- 只改 rootfs：先 `mtd erase` rootfs，再 `di -rootfs`
- 不确定：完整 `uf update.img`

### 11.3 修改 Buildroot 配置

```bash
./build.sh buildroot-config     # menuconfig
./build.sh buildroot
./build.sh firmware
```

往 rootfs 加文件：`buildroot/board/vanxoak/hd_rk3506g_evb_nand/fs-overlay/`

### 11.4 修改设备树

NAND 版设备树：`kernel-6.1/arch/arm/boot/dts/vanxoak-hd-rk3506g-evb-nand-v1.dts`  
公共板级：`vanxoak-hd-rk3506-evb-v1.dtsi`

改完：

```bash
./build.sh kernel
./build.sh firmware
# 烧 boot.img
```

### 11.5 备份

- 每次验证成功的 `update.img` 单独存档
- 记录当时的 defconfig、commit/改动、烧写步骤
- 板子改坏时：进 MaskROM → `uf` 已知good固件（rootfs 变更时先 `mtd erase`）

---

## 12. 关键命令速查

### Docker / 环境

```bash
sg docker -c 'docker ps'
docker images
docker system df
./run-sdk.sh
./build-sdk.sh
```

### 编译

```bash
./build.sh -h
./build.sh rockchip_rk3506_g_evb_nand_defconfig
./build.sh
./build.sh kernel
./build.sh buildroot
./build.sh firmware
```

### 烧写

```bash
T=./tools/linux/Linux_Upgrade_Tool/Linux_Upgrade_Tool/upgrade_tool
sudo $T ld
sudo $T uf output/firmware/update.img
sudo $T pl
sudo $T ef output/firmware/MiniLoaderAll.bin
sudo $T ul -noreset output/firmware/MiniLoaderAll.bin SPINAND
sudo $T di -p output/firmware/parameter.txt
sudo $T di -rootfs output/firmware/rootfs.img
sudo $T rd
```

### 板子内

```bash
cat /proc/cmdline
cat /proc/mtd
ubinfo -a
ls /sys/class/leds/
cat /sys/class/leds/run/trigger
echo none > /sys/class/leds/run/trigger
echo 0 > /sys/class/leds/run/brightness   # 亮（本板实测；DTS 标 active-low 但实物极性相反）
echo 1 > /sys/class/leds/run/brightness   # 灭
gpiodetect
gpioinfo
evtest
```

### 串口

```bash
sudo minicom -s
sudo minicom
minicom -C ~/boot.log -D /dev/ttyUSB0 -b 115200
```

---

## 13. 已知问题与待办

| 项目 | 说明 |
| --- | --- |
| `run` LED 极性 | DTS 标 `GPIO_ACTIVE_LOW`，但本板实测 sysfs `brightness` 是 **0=亮、1=灭**，与代码推导相反；以硬件实测为准。若改 DTS 为 `GPIO_ACTIVE_HIGH` 并重编，语义会变成常见的 1=亮/0=灭 |
| GT911 触摸 I2C 报错 | 启动日志中 `goodix_ts_probe` 多次 `I2C Read ... failed`，触摸可能未接或 DTS/供电需确认；可作为 I2C 调试练习 |
| NAND 坏块处理 | 更换 UBI 镜像前先 `mtd erase` rootfs，避免旧 `image_seq` 残留 |
| `ef` 擦除不彻底 | 已验证 `ef` 后仍可能残留旧 UBI 块；以 U-Boot `mtd erase` 为准 |
| `rkflash.sh` 默认 all | 会烧不存在的 trust.img；用 `uf update.img` 或 `rkflash.sh tb` |
| 首次编译耗时 | `-j4` 约 5 小时；建议保留 `buildroot/dl` 缓存和 `output/` 以支持增量编译 |
| 内存限制 | 128MB DDR，避免跑重型 Qt/桌面；优先 LVGL、轻量 Web |

---

## 附录 A：从零复现步骤

```bash
# 1. 解压 SDK
cd /home/cien/projects/embedded/rk3506
mkdir -p sdk
tar -xzf rk3506_linux6.1_sdk_v1.2.0_evb_all_20260722.tar.gz -C sdk

# 2. 安装/配置 Docker（需要 sudo 密码）
sudo bash docker-env/setup-docker.sh

# 3. 重新登录或 newgrp docker
newgrp docker

# 4. 构建镜像
cd docker-env
./build-image.sh

# 5. 编译（NAND）
./build-sdk.sh

# 6. 板子进 MaskROM，烧写
cd ../sdk/rk3506_linux6.1_sdk_v1.2.0_evb
T=./tools/linux/Linux_Upgrade_Tool/Linux_Upgrade_Tool/upgrade_tool
sudo $T ld
sudo $T uf output/firmware/update.img

# 7. 如 UBI 挂载失败：U-Boot 下擦 rootfs 再烧
#    mtd erase spi-nand0 0x3500000 0xa000000
#    rbrom
#    sudo $T uf output/firmware/update.img

# 8. 串口 115200 确认启动，SSH 登录
#    ssh root@192.168.1.10
```

## 附录 B：版本与文件

| 项目 | 值 |
| --- | --- |
| SDK 压缩包 | `rk3506_linux6.1_sdk_v1.2.0_evb_all_20260722.tar.gz` |
| Manifest | `rk3506_linux6.1_release_v1.2.0_20250310.xml` |
| 内核 | Linux 6.1.118 |
| U-Boot | 2017.09-gfb9e9bd-250310 |
| 容器镜像 | `rk3506-sdk:ubuntu22.04` |
| 完整固件 MD5 | `cdac432eecacaa68c3f14b35f48105bc` |
