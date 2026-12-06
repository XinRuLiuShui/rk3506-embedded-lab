# RK3506 SDK Docker 开发环境

宿主：Debian 13 (trixie)  
容器：Ubuntu 22.04 (jammy) — 与 Rockchip 官方验证的构建环境一致

## 目录说明

| 文件 | 作用 |
| --- | --- |
| `Dockerfile` | Ubuntu 22.04 + RK SDK 构建依赖镜像 |
| `setup-docker.sh` | 安装并配置宿主机 Docker（需 sudo） |
| `build-image.sh` | 构建 `rk3506-sdk:ubuntu22.04` 镜像 |
| `run-sdk.sh` | 启动 SDK 编译容器 |
| `build-sdk.sh` | 非交互全量编译，日志写到 `../build-logs/` |

## 一次性初始化

```bash
# 1. 安装 Docker（需要输入 sudo 密码）
sudo bash /home/cien/projects/embedded/rk3506/docker-env/setup-docker.sh

# 2. 重新登录（或 newgrp docker）使 docker 组生效，然后构建镜像
cd /home/cien/projects/embedded/rk3506/docker-env
./build-image.sh
```

配置说明：

- Docker 数据目录放在 `~/.local/share/docker`（根分区只剩约 8G，/home 有 176G）。
- 已配置 `docker.m.daocloud.io`、`docker.1ms.run` 镜像加速（直连 Docker Hub 会超时）。
- 镜像内 apt 使用清华 Ubuntu 源。

## 日常使用

```bash
cd /home/cien/projects/embedded/rk3506/docker-env

./run-sdk.sh                  # 进入 SDK 根目录的交互 shell
./run-sdk.sh make help        # 在容器内执行单条命令
./run-sdk.sh ./build.sh -h
```

SDK 以 bind mount 方式挂载到容器内 `/home/rk/sdk`，容器用户 uid/gid 与宿主一致（1000:1000），
因此编译产物在宿主上仍属于 `cien`，不会出现 root 属主文件。

容器以 `--privileged` 运行并透传 `/dev/bus/usb`，可直接在容器内使用 `upgrade_tool`、
`rkdeveloptool` 等烧写工具；串口设备（如 `/dev/ttyUSB0`）同样可直接访问。

## 常用构建流程

```bash
./run-sdk.sh
cd /home/rk/sdk

# 查看可用目标与 defconfig（RK3506 例如 rockchip_rk3506_g_evb1_defconfig）
./build.sh -h
make help

# 选择配置后编译
./build.sh rockchip_rk3506_g_evb1_defconfig
./build.sh
# 产物在 output/firmware/ 下
```

> 具体 defconfig 以你的板子为准：`ls device/rockchip/rk3506/*defconfig`。

## 非交互全量编译

```bash
# 默认：NAND 版 defconfig + 全量编译，-j4，日志在 ../build-logs/
./build-sdk.sh

# 其他板型 / 并行数
DEFCONFIG=rockchip_rk3506_g_evb_sd_defconfig JOBS=6 ./build-sdk.sh
```

产物在 `output/firmware/update.img`，可直接用 SDK 自带的
`tools/linux/Linux_Upgrade_Tool/Linux_Upgrade_Tool/upgrade_tool uf` 烧写。

## 自定义

- 换 apt 源：修改 `Dockerfile` 中的 `mirrors.tuna.tsinghua.edu.cn`。
- 换镜像加速器：修改 `setup-docker.sh` 中的 `registry-mirrors`，然后
  `sudo systemctl restart docker`。
- 修改镜像后重新执行 `./build-image.sh`。
