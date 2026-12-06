# -*- coding: utf-8 -*-
"""
sgp30.py —— SGP30 TVOC / eCO2 空气质量传感器驱动

地址固定 0x58。

协议：
    发送 2 字节命令 -> 等待 -> 读回若干字节，每个 2 字节数据后面跟 1 字节 CRC8
    CRC8：多项式 0x31，初值 0xFF

命令：
    0x20 0x03  初始化空气质量测量
    0x20 0x08  测量，返回 6 字节：
                eCO2_H, eCO2_L, CRC, TVOC_H, TVOC_L, CRC

注意：
    - 初始化后建议每秒测量一次，动态基线算法才能正常工作
    - 上电/初始化后的前 15 次测量通常是 eCO2=400ppm、TVOC=0ppb
    - TVOC 的长期精度需要 24 小时 burn-in，短时间演示看趋势即可
"""

import time

from i2cbus import I2CError

SGP30_ADDR = 0x58

_CMD_INIT = (0x20, 0x03)
_CMD_MEASURE = (0x20, 0x08)


def crc8(data):
    """SGP30 使用的 CRC8：多项式 0x31，初值 0xFF。"""
    crc = 0xFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ 0x31) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc


class SGP30Error(I2CError):
    pass


class SGP30(object):

    def __init__(self, bus, addr=SGP30_ADDR):
        self.bus = bus
        self.addr = addr
        self.bus.set_addr(self.addr)

    def _command(self, cmd):
        self.bus.set_addr(self.addr)
        self.bus.write(list(cmd))

    def begin(self):
        """初始化空气质量测量。"""
        self._command(_CMD_INIT)
        time.sleep(0.01)

    def read(self):
        """返回 (eCO2 ppm, TVOC ppb)。"""
        self._command(_CMD_MEASURE)
        time.sleep(0.012)

        self.bus.set_addr(self.addr)
        data = self.bus.read(6)

        if crc8(data[0:2]) != data[2]:
            raise SGP30Error("SGP30 eCO2 数据 CRC 校验失败")
        if crc8(data[3:5]) != data[5]:
            raise SGP30Error("SGP30 TVOC 数据 CRC 校验失败")

        eco2 = (data[0] << 8) | data[1]
        tvoc = (data[3] << 8) | data[4]
        return eco2, tvoc
