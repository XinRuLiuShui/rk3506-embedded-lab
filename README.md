# RK3506 工作区

宿主机 Debian 13 + Ubuntu 22.04 Docker 容器，开发板为万象奥科 HD-RK3506-EVB（NAND 版）。
完整环境搭建、编译、烧写、UBI 故障处理见 [GUIDE.md](GUIDE.md)。

## 目录

```text
rk3506/
├── GUIDE.md                 # 环境搭建 / 编译 / 烧写 / 故障排查
├── docker-env/              # Docker 编译环境
├── apps/                    # 应用项目（rk3506-aht10-oled）
├── kernel-modules/          # 内核模块练习（hello、字符设备、I2C 驱动）
├── docs/                    # 学习计划与笔记（ROADMAP.md）
├── work/                    # 练习代码（hello、i2cprobe、开机闪灯等）
├── scripts/                 # 辅助脚本
├── patches/                 # SDK 改动存档 / 参考补丁
├── build-logs/              # 编译日志（不纳入 git）
├── backups/                 # 固件备份（不纳入 git）
└── sdk/                     # 厂商 SDK（不纳入本仓库）
```

## Git 结构

本工作区采用两层结构：**一个顶层仓库 + SDK 子项目自带的 git 仓库**，
不把 15G SDK 放进一个仓库。应用代码也放在顶层仓库的 `apps/` 下。

### 1. 本仓库（项目级）

跟踪：`GUIDE.md`、`docker-env/`、`apps/`、`kernel-modules/`、`docs/`、`work/`、`scripts/`、`patches/`。
忽略：`sdk/`、`build-logs/`、`backups/`、编译产物。

```bash
cd /home/cien/projects/embedded/rk3506
git status
git log --oneline
```

### 2. SDK 子项目（使用它们自带的 git）

SDK 里这些目录本身就是 git 仓库：

```text
sdk/rk3506_linux6.1_sdk_v1.2.0_evb/kernel-6.1/.git
sdk/rk3506_linux6.1_sdk_v1.2.0_evb/u-boot/.git
sdk/rk3506_linux6.1_sdk_v1.2.0_evb/buildroot/.git
sdk/rk3506_linux6.1_sdk_v1.2.0_evb/rtos/.git
sdk/rk3506_linux6.1_sdk_v1.2.0_evb/hal/.git
```

本地改动统一放在 `local-work` 分支上：

```bash
SDK=/home/cien/projects/embedded/rk3506/sdk/rk3506_linux6.1_sdk_v1.2.0_evb

# 看改了什么
git -C $SDK/kernel-6.1 status
git -C $SDK/kernel-6.1 diff

# 提交
git -C $SDK/kernel-6.1 add arch/arm/boot/dts/xxx.dts
git -C $SDK/kernel-6.1 commit -m "描述改动"

# 看历史
git -C $SDK/kernel-6.1 log --oneline -5
git -C $SDK/kernel-6.1 show HEAD
```

u-boot、buildroot 同理，各自在自己的仓库里提交。

### 3. 应用项目（本仓库 `apps/` 下）

`apps/rk3506-aht10-oled/` 是应用代码的权威副本，随本仓库一起跟踪。
Obsidian 里的同名目录保留作笔记/副本，**不再单独建 git 仓库**；
修改应用请以 `apps/` 下的代码为准。

原来的应用 git 历史已备份到：

```text
backups/rk3506-aht10-oled-history.bundle
```

`backups/` 不纳入仓库。

## 记录 SDK 改动

每次改完 SDK（未提交或已提交前），可以运行：

```bash
./scripts/record-sdk-changes.sh
```

它会把 kernel / u-boot / buildroot 的 `status`、`diff`、`diffstat`
导出到 `patches/<时间戳>/`，方便留档。

## 当前硬件配置决策

| 项目 | 决策 |
| --- | --- |
| OLED | 接 `EXP_I2C0`，使用 `/dev/i2c-0`，地址 `0x3C` |
| AHT10 | 接 `EXP_I2C0`（与 OLED 并联），地址 `0x38` |
| I2C1 | **暂不使用**。`EXP_I2C1` 实际接 GPIO0_B3/B4（`rm_io11/rm_io12`），与板载 SAI1 音频复用，开启会牺牲音频 |
| 音频 | 保留 SAI1（ES8388） |
| 内核 DTS | 已恢复为厂商原始状态；之前错误的 `rm_io1/rm_io3` 实验存档在 `patches/experiments/` |

> 板子当前运行的 boot 里仍带着那次实验的 i2c1（`/dev/i2c-1`），但项目使用 i2c0，
> 不影响功能；以后重新编译内核时源码已是干净的，i2c1 会消失。

参考：`patches/reference/i2c1-exp-header-b3-b4.md` 记录了 EXP_I2C1 的正确引脚
和与 SAI1 的冲突，如果以后确实要用 I2C1，可以按那份文档修改。

## 常用命令

```bash
# 进入编译容器
cd docker-env && ./run-sdk.sh

# 全量编译
./build-sdk.sh

# 只编内核
cd docker-env && ./run-sdk.sh
# 容器内：cd /home/rk/sdk && ./build.sh kernel

# 备份固件
./work/backup-firmware.sh
```
