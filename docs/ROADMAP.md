# RK3506 内核驱动学习计划（4 小时/天）

> 目标：从“用户空间 I2C 开发者”进阶到“能独立编写 Linux I2C 客户端驱动”，
> 并完成一个可写进简历的作品。
>
> 投入：每周 5 天 × 4 小时 ≈ 20 小时；10 周（含 1 周缓冲）。
>
> 原则：每周一个能演示的产出；每周五提交 git + 更新 README；不要等看完书再动手。

---

## 里程碑

- [x] M1 `hello.ko` 能加载/卸载，dmesg 有输出
- [x] M2 用 C 直接操作 `/dev/i2c-0`，读出 AHT20 数据
- [x] M3 字符设备驱动 + 用户态测试

> 2026-12-06：M3 完成（`mychar` major=241）。AHT20 驱动骨架已加入，
> 发现内核未开 `CONFIG_HWMON`，已加入 defconfig 并在 i2c0 下添加
> `compatible = "xinru,aht20"` 节点，正在重编 boot。程序
- [x] M4 设备树里出现 AHT20 节点，`/proc/device-tree` 可见
- [x] M5 AHT20 I2C 客户端驱动 + hwmon，`/sys/class/hwmon` 可读

> 2026-12-06：M4/M5 完成。`/sys/bus/i2c/devices/0-0038` 由设备树创建，
> `hwmon1` 名称为 `aht20`，`temp1_input=27771`（27.771 °C），
> `humidity1_input=99999`（模块湿度输出仍异常，待换模块验证）。
> 内核需要 `CONFIG_HWMON=y`，已加入 NAND/SD defconfig。
- [ ] M6 IIO 或中断驱动 + 调试工具
- [ ] M7 Capstone + GitHub 作品集

---

## 周计划

| 周 | 主题 | 具体任务 | 产出 / 验收 |
| --- | --- | --- | --- |
| **1** | 模块基础 + C 桥接 | 编译/加载/卸载 `hello.ko`；`module_param`；`/proc/hello`；用 C 重写 I2C 访问并读 AHT20 | `hello.ko` + dmesg；`apps/c-i2c/` 能打印温湿度 |
| **2** | 字符设备（一） | `cdev`、`file_operations`、`open/read/write`、`copy_to_user`、`class_create` | `mychar` 基本读写；用户态测试 |
| **3** | 字符设备（二） | `ioctl` 命令码、`copy_from_user`、锁、多个打开、`checkpatch.pl` | 完整 `mychar` + 测试程序 + 通过 checkpatch |
| **4** | 设备树 | DTS 语法、`compatible`、`/proc/device-tree`、`dtc`；i2c0 下加 AHT20 节点；重编 boot | DTS patch；节点可见；能解释匹配机制 |
| **5** | AHT20 驱动（一） | `i2c_driver`、`of_match_table`、`probe/remove`、`i2c_transfer`；先打印读数 | 驱动能 probe，dmesg 打印温湿度 |
| **6** | AHT20 驱动（二） | `hwmon` 注册 `temp1_input` / `humidity1_input`；sysfs 读取 | `cat /sys/class/hwmon/hwmonX/temp1_input` 有值 |
| **7** | 用户态集成 | 用户态从 hwmon 读数据，显示到 OLED；替换 Python AHT20 路径 | 内核驱动 + OLED 仪表盘；README 架构图 |
| **8** | IIO + 调试 | IIO 通道/缓冲区，或给 BH1750 写 IIO 驱动；dynamic debug、ftrace | IIO 驱动或调试笔记 |
| **9** | 中断 + Capstone | GPIO 按键中断/工作队列；整合驱动 + OLED + 文档/截图 | 中断驱动 + Capstone 初版 |
| **10** | 缓冲 / 作品集 | 修 bug、补 README、演示视频、简历条目；可选 SGP30/BH1750 驱动 | GitHub release + 完整作品集 |

---

## 每周节奏

```text
周一：读概念 + 看内核源码（2h），列本周任务（1h），搭代码骨架（1h）
周二～周四：写代码、编译、上板验证（每天 4h）
周五：整理 README、截图/dmesg、git commit + push（3h），复盘（1h）
周末：补漏或休息
```

**每周五必须有一个 commit**，提交信息写清楚“做了什么、怎么验证”。

---

## 第 1 周任务清单

### 1. hello_module

- [x] `./build.sh` 生成 `hello.ko`
- [x] `insmod` 后 `dmesg` 看到 `hello: loaded`
- [x] `rmmod` 后看到 `hello: unloaded`
- [x] README 里记录实际 dmesg 输出

### 2. 模块参数 + /proc

- [x] 增加 `module_param(count, int, 0644)`
- [x] `insmod hello.ko count=5` 打印 5 次
- [x] 增加 `/proc/hello`，`cat /proc/hello` 能读取模块状态

### 3. C 版 I2C

- [x] 在 `apps/c-i2c/` 用 `open("/dev/i2c-0")` + `ioctl(I2C_SLAVE)` + `read/write` 读取 AHT20
- [x] 用 SDK 交叉工具链编译，`scp` 到板子运行
- [x] 对比 Python 版 `i2cbus.py`，能解释每个系统调用

> 2026-12-06：M1/M2 完成。AHT20 湿度 100.00% 已确认 C/Python 一致，
> `raw=18 FF FF F6 ...`（湿度字段为最大值），判定为模块输出异常，待换模块验证；
> 不阻塞后续学习。M3 `mychar` 骨架已准备。

---

## 资源和检查点

- 讲义：Bootlin *Linux kernel and driver development*
- 书：LDD3 第 1-3、5、8、9、14 章
- 内核文档：`Documentation/driver-api/i2c.rst`、`hwmon`、`iio`、`devicetree`
- 源码：`drivers/i2c/busses/i2c-rk3x.c`、`drivers/hwmon/`、`drivers/iio/`
- 每周五把代码、dmesg、截图提交到
  `https://github.com/XinRuLiuShui/rk3506-embedded-lab`

---

## 简历/面试准备

每完成一个里程碑，补一条可量化的描述，例如：

- 在 RK3506（ARM Cortex-A7，Linux 6.1）上编写 I2C 客户端驱动，使用 hwmon 暴露温湿度
- 独立完成设备树节点配置、out-of-tree 模块交叉编译、内核日志与 ftrace 调试
- 将内核驱动与 SSD1306 OLED 用户态仪表盘集成，支持 AHT20/BH1750/SGP30

面试常问：启动流程、模块生命周期、字符设备、设备树匹配、I2C 子系统、并发与锁、调试手段。
