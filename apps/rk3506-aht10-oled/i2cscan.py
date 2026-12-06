#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
i2cscan.py —— i2cdetect 的替代品

为什么需要它？
    这份 SDK 的 buildroot 配置里 BR2_PACKAGE_I2C_TOOLS 是关的
    （在 buildroot/configs/rockchip_hd_rk3506g_evb_nand_defconfig 第 1966 行），
    所以板子上没有 i2cdetect 命令。这个脚本干的是同一件事。

跑法：
    python3 i2cscan.py            # 扫描所有存在的 /dev/i2c-N
    python3 i2cscan.py 1          # 只扫 /dev/i2c-1
"""

import sys

from i2cbus import I2CBus, I2CError, list_buses

# 常见器件的地址，扫到之后直接标出来，省得你一个个去查手册
KNOWN = {
    0x11: "ES8388 音频 codec",
    0x38: "AHT10 / AHT20 温湿度",
    0x3C: "SSD1306 OLED（常见）",
    0x3D: "SSD1306 OLED（备选地址）",
    0x50: "AT24Cxx EEPROM",
    0x51: "PCF8563 RTC",
    0x57: "AT24Cxx EEPROM",
    0x5D: "GT9xx 电容触摸",
    0x68: "DS1339 RTC / RJGT102 加密芯片 / DS1307",
    0x76: "BMP280 / BME280",
    0x77: "BMP180 / BME280",
}


def scan_one(bus_num):
    print("=" * 58)
    print("/dev/i2c-%d" % bus_num)
    print("=" * 58)

    try:
        bus = I2CBus(bus_num)
    except I2CError as exc:
        print("  打不开：%s" % exc)
        return None

    found = bus.scan()
    bus.close()

    if not found:
        print("  没有扫到任何设备。")
        print("  （如果这里本该有设备，先确认这条总线在设备树里是 okay 的。）")
        return found

    print("  地址    说明")
    print("  ------  ------------------------------------------")
    for addr in found:
        note = KNOWN.get(addr, "")
        print("  0x%02X    %s" % (addr, note))

    return found


def main():
    buses = []
    if len(sys.argv) > 1:
        buses = [int(a) for a in sys.argv[1:]]
    else:
        buses = list_buses()

    if not buses:
        print("系统里没有 /dev/i2c-N。")
        print("检查内核配置：ls /dev/i2c-*")
        return 1

    for num in buses:
        scan_one(num)

    print()
    print("提示：想确认地址对不对，可以让设备动一下再看有没有变化；")
    print("      AHT10 固定是 0x38，SSD1306 通常是 0x3C。")
    return 0


if __name__ == "__main__":
    sys.exit(main())