#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
i2cprobe.py —— 用多种方式探测 I2C 地址，定位“扫描不到设备”的原因

在板子上运行：
    python3 i2cprobe.py 0 1

对每条总线，用四种方法探测常见地址：
    quick    : SMBus quick write（项目原 scan 使用的方法）
    readbyte : SMBus read byte（i2cdetect -r 的方式）
    write1   : I2C_SLAVE + os.write 一个字节 0x00（普通 I2C 写）
    read1    : I2C_SLAVE + os.read 一个字节（普通 I2C 读）

如果 quick 全是 ERR、但 write1/read1 能 ok，说明问题在探测方法，
不是接线；改 i2cbus.py 的 probe() 即可。
"""

import ctypes
import fcntl
import os
import sys

I2C_SLAVE = 0x0703
I2C_SMBUS = 0x0720

I2C_SMBUS_WRITE = 0
I2C_SMBUS_READ = 1
I2C_SMBUS_QUICK = 0
I2C_SMBUS_BYTE = 1


class _Data(ctypes.Union):
    _fields_ = [
        ("byte", ctypes.c_uint8),
        ("word", ctypes.c_uint16),
        ("block", ctypes.c_uint8 * 34),
    ]


class _Ioctl(ctypes.Structure):
    _fields_ = [
        ("read_write", ctypes.c_ubyte),
        ("command", ctypes.c_ubyte),
        ("size", ctypes.c_uint32),
        ("data", ctypes.POINTER(_Data)),
    ]


def _setaddr(fd, addr):
    fcntl.ioctl(fd, I2C_SLAVE, addr)


def quick(fd, addr):
    _setaddr(fd, addr)
    d = _Ioctl(I2C_SMBUS_WRITE, 0, I2C_SMBUS_QUICK, None)
    fcntl.ioctl(fd, I2C_SMBUS, d)
    return "ok"


def readbyte(fd, addr):
    _setaddr(fd, addr)
    data = _Data()
    d = _Ioctl(I2C_SMBUS_READ, 0, I2C_SMBUS_BYTE, ctypes.pointer(data))
    fcntl.ioctl(fd, I2C_SMBUS, d)
    return "ok(%02x)" % data.byte


def write1(fd, addr):
    _setaddr(fd, addr)
    os.write(fd, b"\x00")
    return "ok"


def read1(fd, addr):
    _setaddr(fd, addr)
    b = os.read(fd, 1)
    return "ok(%s)" % b.hex()


def attempt(fn, fd, addr):
    try:
        return fn(fd, addr)
    except OSError as exc:
        return "ERR %s" % exc


def main():
    buses = sys.argv[1:] or ["0", "1"]
    for bus in buses:
        path = "/dev/i2c-%s" % bus
        try:
            fd = os.open(path, os.O_RDWR)
        except OSError as exc:
            print("== %s 打不开：%s" % (path, exc))
            continue

        print("== %s" % path)
        for addr in (0x11, 0x38, 0x3C, 0x3D, 0x5D, 0x68):
            print("  0x%02X  quick=%-16s readbyte=%-12s write1=%-12s read1=%s" % (
                addr,
                attempt(quick, fd, addr),
                attempt(readbyte, fd, addr),
                attempt(write1, fd, addr),
                attempt(read1, fd, addr)))
        os.close(fd)


if __name__ == "__main__":
    main()
