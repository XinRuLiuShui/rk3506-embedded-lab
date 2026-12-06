# -*- coding: utf-8 -*-
"""
aht10.py —— AHT10 / AHT20 温湿度传感器驱动

I2C 地址固定 0x38（AHT10 和 AHT20 都是），出厂不可改。

通信流程很简单，三步：
    1. 初始化（0xE1）—— 上电后必须做一次
    2. 触发测量（0xAC 0x33 0x00）
    3. 等 80 毫秒左右，读回 6 个字节

读回来的 6 个字节是这样排的（手册第 5 节）：

    字节 0   状态位。bit7 = 忙，bit3 = 已校准
    字节 1   湿度 [19:12]
    字节 2   湿度 [11:4]
    字节 3   湿度 [3:0] 在高 4 位，温度 [19:16] 在低 4 位   ← 这一个字节两家共用
    字节 4   温度 [15:8]
    字节 5   温度 [7:0]

注意字节 3 被两个量分着用，这是最容易写错的地方。

换算公式（原始值是 20 位，满量程 2^20 = 1048576）：
    湿度 %  = 原始值 / 2^20 * 100
    温度 °C = 原始值 / 2^20 * 200 - 50
"""

import time

from i2cbus import I2CError

AHT10_ADDR = 0x38

_CMD_INIT = 0xE1        # 初始化 / 校准
_CMD_TRIGGER = 0xAC     # 触发测量
_CMD_SOFT_RESET = 0xBA  # 软复位


class AHT10Error(I2CError):
    pass


class AHT10(object):
    """AHT10 温湿度传感器。

        sensor = AHT10(bus)
        sensor.begin()
        temp, humi = sensor.read()
    """

    def __init__(self, bus, addr=AHT10_ADDR):
        self.bus = bus
        self.addr = addr
        self.bus.set_addr(self.addr)

    # ---------- 初始化 ----------

    def reset(self):
        """软复位。复位后要等一会儿才能再发命令。"""
        self.bus.set_addr(self.addr)
        self.bus.write([_CMD_SOFT_RESET])
        time.sleep(0.03)

    def begin(self):
        """上电初始化。构造完对象后必须调用一次。

        AHT10 和 AHT20 的初始化命令不一样（0xE1 和 0xBE），
        但两者都认 0xE1。所以先发 0xE1，再检查"已校准"标志位；
        如果没校准成功，补一条 AHT20 的命令。
        这样同一份代码两种模块都能用——市面上很多标着 AHT10 的模块，
        里面其实是 AHT20。
        """
        # 手册要求上电后至少等 20ms，这里给足 100ms 更保险
        time.sleep(0.1)

        self.bus.set_addr(self.addr)
        try:
            self.bus.write([_CMD_INIT, 0x08, 0x00])
        except I2CError as exc:
            raise AHT10Error(
                "初始化命令发不出去。检查一下接线：\n"
                "  VCC 接 3.3V、GND 接 GND、SDA/SCL 有没有接反、\n"
                "  上拉电阻在不在（模块一般自带上拉）。\n"
                "原始错误：%s" % exc)
        time.sleep(0.05)

        status = self._read_status()
        if not (status & 0x08):
            # 没校准成功，按 AHT20 的方式再试一次
            self.bus.write([0xBE, 0x08, 0x00])
            time.sleep(0.05)
            status = self._read_status()
            if not (status & 0x08):
                raise AHT10Error(
                    "初始化后仍然没有校准（状态字节 = 0x%02X）。\n"
                    "传感器可能没焊好，或者供电不稳。" % status)

    # ---------- 读数据 ----------

    def _read_status(self):
        self.bus.set_addr(self.addr)
        data = self.bus.read(1)
        return data[0]

    def read(self):
        """返回 (温度 °C, 湿度 %)。失败时抛 AHT10Error。"""
        # 1) 触发一次测量
        self.bus.set_addr(self.addr)
        self.bus.write([_CMD_TRIGGER, 0x33, 0x00])

        # 2) 等它测完。手册说典型 75ms，这里给 80ms。
        time.sleep(0.08)

        # 3) 读 6 个字节
        self.bus.set_addr(self.addr)
        data = self.bus.read(6)

        status = data[0]
        if status & 0x80:
            # 还在忙，再等一会儿重试几次
            for _ in range(5):
                time.sleep(0.02)
                data = self.bus.read(6)
                status = data[0]
                if not (status & 0x80):
                    break
            else:
                raise AHT10Error("传感器一直处于忙状态（状态字节 = 0x%02X）" % status)

        raw_humi = (data[1] << 12) | (data[2] << 4) | (data[3] >> 4)
        raw_temp = ((data[3] & 0x0F) << 16) | (data[4] << 8) | data[5]

        humidity = raw_humi * 100.0 / 1048576.0
        temperature = raw_temp * 200.0 / 1048576.0 - 50.0

        return temperature, humidity


def test(bus_num=1, addr=AHT10_ADDR):
    """命令行自检：python3 aht10.py [总线号]"""
    import sys

    from i2cbus import I2CBus

    if len(sys.argv) > 1:
        bus_num = int(sys.argv[1])

    print("打开 /dev/i2c-%d ..." % bus_num)
    with I2CBus(bus_num, addr) as bus:
        sensor = AHT10(bus, addr)
        sensor.begin()
        print("初始化完成。连续读 5 次，每次间隔 2 秒：")
        for i in range(5):
            temp, humi = sensor.read()
            print("  第 %d 次： 温度 %.2f °C   湿度 %.2f %%" % (i + 1, temp, humi))
            if i < 4:
                time.sleep(2)


if __name__ == "__main__":
    test()