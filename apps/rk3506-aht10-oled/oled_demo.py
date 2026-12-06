#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
oled_demo.py —— 独立操作 SSD1306 OLED（不需要 AHT10）

适用：OLED 接在 /dev/i2c-0，地址 0x3C。
运行：
    python3 oled_demo.py

演示内容：
    1. 文字
    2. 矩形/线条
    3. 进度条
    4. 自定义点阵图标 + 反色
    5. 数字计数器动画

核心用法：
    bus  = I2CBus(0)
    oled = SSD1306(bus, 0x3C)
    oled.clear()
    oled.draw_text(0, 0, "Hello", 2)
    oled.show()          # 画完统一推给屏幕
"""

import sys
import time

from i2cbus import I2CBus, I2CError
from ssd1306 import SSD1306

BUS = 0          # OLED 现在接在 i2c0
ADDR = 0x3C      # 多数模块是 0x3C，少数是 0x3D


def show_text(oled):
    oled.clear()
    oled.draw_text(0, 0, "RK3506", 2)
    oled.draw_text(0, 20, "SSD1306 128x64", 1)
    oled.draw_text_center(38, "Hello!", 2)
    oled.draw_text_center(58, "i2c-0  0x3C", 1)
    oled.show()
    time.sleep(2)


def show_shapes(oled):
    oled.clear()
    oled.rect(0, 0, oled.width, oled.height)
    oled.fill_rect(4, 4, 20, 20)
    oled.rect(100, 4, 24, 24)
    oled.hline(4, 40, 120)
    oled.vline(64, 30, 30)
    oled.draw_text_center(46, "shapes", 1)
    oled.show()
    time.sleep(2)


def show_progress(oled):
    oled.clear()
    oled.draw_text(0, 0, "progress", 1)
    for p in range(0, 101, 5):
        oled.fill_rect(0, 20, 128, 14, 0)
        oled.rect(0, 20, 128, 14)
        oled.fill_rect(2, 22, int(124 * p / 100), 10)
        oled.draw_text_center(40, "%3d%%" % p, 2)
        oled.show()
        time.sleep(0.05)


def show_icon(oled):
    # '1' 或 '#' 表示点亮，'0' 表示熄灭
    heart = [
        "01100110",
        "11111111",
        "11111111",
        "11111111",
        "01111110",
        "00111100",
        "00011000",
        "00000000",
    ]
    oled.clear()
    oled.bitmap(56, 8, heart, scale=2)
    oled.draw_text_center(40, "OLED OK", 2)
    oled.show()
    time.sleep(2)

    oled.invert(True)
    time.sleep(0.6)
    oled.invert(False)


def show_counter(oled):
    oled.clear()
    oled.draw_text(0, 0, "counter", 1)
    for i in range(100):
        oled.fill_rect(0, 16, 128, 40, 0)
        oled.draw_text_center(20, str(i), 4)
        oled.show()
        time.sleep(0.3)


def main():
    try:
        bus = I2CBus(BUS)
        oled = SSD1306(bus, ADDR)
    except I2CError as exc:
        print("OLED 初始化失败：%s" % exc)
        print("检查：/dev/i2c-0 是否存在、OLED 是否接在 EXP_I2C0、地址是否 0x3C")
        return 1

    oled.contrast(0xCF)

    show_text(oled)
    show_shapes(oled)
    show_progress(oled)
    show_icon(oled)
    show_counter(oled)

    oled.clear()
    oled.show()
    bus.close()
    print("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
