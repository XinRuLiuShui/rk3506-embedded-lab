# -*- coding: utf-8 -*-
"""
bh1750.py —— BH1750 光照传感器驱动

地址：
    0x23  ADDR 接低（模块默认）
    0x5C  ADDR 接高

用法：
    sensor = BH1750(bus)          # 自动探测 0x23 / 0x5C
    lux = sensor.read()

工作方式：
    初始化时发送“上电 + 连续高分辨率模式”，之后每次 read() 直接读 2 个字节。
    换算：lux = 原始值 / 1.2
"""

import time

from i2cbus import I2CError

BH1750_ADDR_LOW = 0x23
BH1750_ADDR_HIGH = 0x5C

_CMD_POWER_ON = 0x01
_CMD_CONT_H_RES = 0x10


class BH1750Error(I2CError):
    pass


class BH1750(object):

    def __init__(self, bus, addr=None):
        self.bus = bus

        if addr is None:
            if bus.probe(BH1750_ADDR_LOW):
                addr = BH1750_ADDR_LOW
            elif bus.probe(BH1750_ADDR_HIGH):
                addr = BH1750_ADDR_HIGH
            else:
                raise BH1750Error(
                    "没找到 BH1750（0x23 / 0x5C 都没有应答）")

        self.addr = addr
        self.bus.set_addr(self.addr)
        self.bus.write([_CMD_POWER_ON])
        self.bus.write([_CMD_CONT_H_RES])

        # 高分辨率模式最大转换时间 180ms
        time.sleep(0.18)

    def read(self):
        """返回光照强度，单位 lx。"""
        self.bus.set_addr(self.addr)
        data = self.bus.read(2)
        raw = (data[0] << 8) | data[1]
        return raw / 1.2
