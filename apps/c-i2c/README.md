# C 版 I2C 读取 AHT20

这是 Python 版 `i2cbus.py` 的 C 对照，用来理解用户空间和内核的边界。

## 系统调用对照

| Python | C | 作用 |
| --- | --- | --- |
| `os.open("/dev/i2c-0", os.O_RDWR)` | `open("/dev/i2c-0", O_RDWR)` | 打开 I2C 字符设备 |
| `fcntl.ioctl(fd, I2C_SLAVE, addr)` | `ioctl(fd, I2C_SLAVE, addr)` | 告诉内核接下来访问哪个从机地址 |
| `os.write(fd, cmd)` | `write(fd, cmd, len)` | 发命令 |
| `os.read(fd, n)` | `read(fd, buf, n)` | 读数据 |
| `time.sleep(0.08)` | `nanosleep(...)` | 等待测量完成 |

`I2C_SLAVE` 是一个**黏性设置**：设一次之后，后续 `read/write` 都发给这个地址。

## 编译

```bash
cd /home/cien/projects/embedded/rk3506/apps/c-i2c
./build.sh
```

产物是 ARM 32 位可执行文件。

## 部署运行

```bash
scp c-i2c root@192.168.1.10:/tmp/
ssh root@192.168.1.10 /tmp/c-i2c
```

预期：

```text
init 0xE1 not accepted, trying next
AHT20 init OK (cmd 0xBE, status 0x18)
1: 23.51 C, 45.18 %
2: 23.52 C, 45.20 %
...
```

第一行 `init 0xE1 not accepted` 是**正常**的：AHT20 不接受 AHT10 的初始化命令，
程序会自动改用 `0xBE`。

## 调试原始数据

```bash
/tmp/c-i2c --raw
```

输出会多一行 6 个原始字节：

```text
raw: 18 FF FF FF 6B 80
```

## 湿度一直 100.00%？

先和 Python 版对比：

```bash
ssh root@192.168.1.10 'cd /root/aht10-oled && python3 aht10.py 0'
```

- **Python 也是 100%**：模块/环境问题
  - 程序已经自动发过一次软复位 `0xBA`；仍不行就检查 VCC 3.3V、GND、SDA/SCL
  - 换一个 AHT20/AHT10 模块
  - 传感器长时间处于高湿环境或已损坏
- **Python 正常**：C 版读取/解析问题
  - 运行 `/tmp/c-i2c --raw` 看原始字节
  - 对照 AHT20 手册检查字节 3 的高 4 位（湿度低 4 位）和低 4 位（温度高 4 位）
- `raw` 里如果湿度相关字节是 `FF FF`，基本可以确定是模块输出异常，而不是解析公式

## 为什么这一步重要

写完这个程序，你就把 Python 那几行背后的东西全部走了一遍：

```text
用户空间 open/ioctl/read/write
        ↓ 系统调用
内核 i2c-dev 驱动
        ↓
i2c-rk3x 控制器驱动
        ↓
SCL/SDA 时序
        ↓
AHT20
```

后面写内核 I2C 驱动时，你只是把中间那层从 `i2c-dev` 换成了自己的 `i2c_driver`。
