# -*- coding: utf-8 -*-
"""
i2cbus.py —— 纯 Python 标准库实现的 I2C 访问层

为什么不用 python-smbus / smbus2？
    这块板子的 rootfs 里没有装。buildroot 配置里
    BR2_PACKAGE_PYTHON_SMBUS_CFFI 是关的，而板子通常没有外网，
    pip 装不了。所以直接跟内核的 i2c-dev 打交道，不依赖任何第三方模块。

前置条件（本 SDK 已经满足，不用改）：
    kernel-6.1/arch/arm/configs/vanxoak_hd_rk3506g_evb_nand_defconfig
        CONFIG_I2C=y
        CONFIG_I2C_CHARDEV=y      ← 有它才有 /dev/i2c-N
        CONFIG_I2C_RK3X=y

用到的两个 ioctl（定义在 <linux/i2c-dev.h>）：
    I2C_SLAVE  0x0703   告诉内核：接下来的读写都发给这个从机地址
    I2C_SMBUS  0x0720   发起一次 SMBus 传输，用来做"快速写"探测
"""

import ctypes
import fcntl
import os
import time

I2C_SLAVE = 0x0703
I2C_SMBUS = 0x0720

I2C_SMBUS_WRITE = 0
I2C_SMBUS_QUICK = 0


class _smbus_ioctl_data(ctypes.Structure):
    """对应内核里的 struct i2c_smbus_ioctl_data。"""
    _fields_ = [
        ("read_write", ctypes.c_ubyte),
        ("command", ctypes.c_ubyte),
        ("size", ctypes.c_uint32),
        ("data", ctypes.c_void_p),
    ]


class I2CError(OSError):
    """I2C 通信出错。消息写得直白一点，方便直接打印给人看。"""


class I2CBus(object):
    """一条 I2C 总线，对应一个 /dev/i2c-N。

    可以这样用：

        with I2CBus(1, 0x38) as bus:
            bus.write([0xAC, 0x33, 0x00])
            data = bus.read(6)

    也可以随时用 set_addr() 切换从机地址，在同一条总线上跟多个设备说话：

        with I2CBus(1) as bus:
            bus.set_addr(0x38).write([...])     # AHT10
            bus.set_addr(0x3C).write([...])     # OLED
    """

    def __init__(self, bus_num, addr=None):
        self.bus_num = bus_num
        self.path = "/dev/i2c-%d" % bus_num
        self.fd = None
        self.addr = None

        try:
            self.fd = os.open(self.path, os.O_RDWR)
        except FileNotFoundError:
            raise I2CError(
                "打不开 %s。两种可能：\n"
                "  1. 这条 I2C 总线在设备树里还是 status = \"disabled\"\n"
                "  2. 内核没开 CONFIG_I2C_CHARDEV\n"
                "先执行 ls /dev/i2c-* 看看有哪几条总线。" % self.path)
        except PermissionError:
            raise I2CError("没有权限打开 %s，请用 root 运行。" % self.path)
        except OSError as exc:
            raise I2CError("打开 %s 失败：%s" % (self.path, exc))

        if addr is not None:
            self.set_addr(addr)

    # ---------- 生命周期 ----------

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass

    # ---------- 基本操作 ----------

    def set_addr(self, addr):
        """告诉内核：接下来的读写都发给这个从机地址。返回 self，方便链式调用。"""
        if self.fd is None:
            raise I2CError("总线已经关闭了")
        try:
            fcntl.ioctl(self.fd, I2C_SLAVE, addr)
        except OSError as exc:
            raise I2CError(
                "地址 0x%02X 没有应答（%s）。\n"
                "先跑 i2cscan.py 确认设备到底在不在、地址对不对。"
                % (addr, exc))
        self.addr = addr
        return self

    def write(self, data):
        """往当前从机地址写一串字节。"""
        if self.addr is None:
            raise I2CError("还没设置从机地址，先调用 set_addr()")
        data = bytes(data)
        try:
            os.write(self.fd, data)
        except OSError as exc:
            raise I2CError("写 0x%02X 失败：%s" % (self.addr, exc))
        return len(data)

    def read(self, n):
        """从当前从机地址读 n 个字节。

        内核有时候会分批返回，所以这里循环读满为止。
        """
        if self.addr is None:
            raise I2CError("还没设置从机地址，先调用 set_addr()")

        buf = bytearray()
        deadline = time.time() + 2.0
        while len(buf) < n:
            try:
                chunk = os.read(self.fd, n - len(buf))
            except OSError as exc:
                raise I2CError("读 0x%02X 失败：%s" % (self.addr, exc))
            if chunk:
                buf.extend(chunk)
                continue
            if time.time() > deadline:
                break
            time.sleep(0.002)

        if len(buf) != n:
            raise I2CError("想读 %d 字节，只读回 %d 字节" % (n, len(buf)))
        return bytes(buf)

    def write_read(self, data, n):
        """先写（不带 STOP 的话由内核决定），再读 n 字节。"""
        self.write(data)
        return self.read(n)

    # ---------- 探测 ----------

    def probe(self, addr):
        """探测某个地址上有没有设备。

        用的是 SMBus "quick write"（零长度传输），和 i2cdetect 的做法一样。
        这种方式对绝大多数芯片都是安全的——它只发地址，不碰任何寄存器。
        """
        if self.fd is None:
            return False
        try:
            fcntl.ioctl(self.fd, I2C_SLAVE, addr)
        except OSError:
            return False

        payload = _smbus_ioctl_data(I2C_SMBUS_WRITE, 0, I2C_SMBUS_QUICK, None)
        try:
            fcntl.ioctl(self.fd, I2C_SMBUS, payload)
            return True
        except OSError:
            return False

    def scan(self, first=0x03, last=0x77):
        """扫描整条总线，返回有应答的地址列表。"""
        found = []
        for addr in range(first, last + 1):
            if self.probe(addr):
                found.append(addr)
        # 探测完把地址设回去，别让调用方拿到一个意外状态
        if self.addr is not None:
            try:
                fcntl.ioctl(self.fd, I2C_SLAVE, self.addr)
            except OSError:
                self.addr = None
        return found


def list_buses():
    """列出系统里存在的 /dev/i2c-N，返回编号列表。"""
    nums = []
    try:
        names = os.listdir("/dev")
    except OSError:
        return nums
    for name in names:
        if not name.startswith("i2c-"):
            continue
        try:
            nums.append(int(name[4:]))
        except ValueError:
            continue
    return sorted(nums)


def open_bus(bus_num, addr=None):
    """打开一条总线；失败时抛出 I2CError，消息可以直接打印。"""
    return I2CBus(bus_num, addr)