#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
main.py —— 把 AHT10 读到的温湿度画到 SSD1306 OLED 上

跑法：
    python3 main.py                  # 用下面 CONFIG 里的默认参数
    python3 main.py --bus 0          # 换一条 I2C 总线
    python3 main.py --once           # 只读一次画一屏就退出（用来测接线）
    python3 main.py --list           # 列出系统里有哪些 I2C 总线

屏幕布局（128x64）：

    y=0    TEMP                    AHT10      <- 小字标签
    y=9    23.5C                              <- 大字，缩放 3 倍
    y=33   HUMI
    y=42   45.2%
"""

import argparse
import signal
import sys
import time

from aht10 import AHT10, AHT10Error
from i2cbus import I2CBus, I2CError, list_buses
from ssd1306 import SSD1306

# ============================================================
#  改这里就够了
# ============================================================
CONFIG = {
    # I2C 总线编号。板子上现在有几条，用 --list 看。
    # 本板 EXP_I2C0 已实测可用，直接使用 i2c0。
    # EXP_I2C1 实际接 GPIO0_B3/B4，与 SAI1 音频复用，不建议使用。
    "bus": 0,

    # OLED 地址。多数模块是 0x3C，少数是 0x3D。
    # 拿不准就跑 i2cscan.py，它会告诉你扫到了什么。
    "oled_addr": 0x3C,

    # AHT10 / AHT20 地址固定是 0x38
    "aht10_addr": 0x38,

    # 多久读一次（秒）。AHT10 手册建议不要快于 1 秒一次，
    # 2 秒既够用又不容易让传感器自热影响读数。
    "interval": 2.0,

    # 屏幕亮度 0-255
    "contrast": 0xCF,
}

# 屏幕布局
UNIT_X = 76          # 单位（C / %）的横坐标
ROW_HEADER_Y = 0
ROW_TEMP_Y = 9
ROW_HUMI_LABEL_Y = 33
ROW_HUMI_Y = 42

_running = True


def _on_signal(signum, frame):
    global _running
    _running = False


def fit_scale(text, max_px, base=3):
    """挑一个能塞进 max_px 宽度的最大缩放倍数。

    零下温度会多一个负号（"-12.3"），3 倍缩放就放不下了，
    这个函数会自动降到 2 倍，不用你操心。
    """
    scale = base
    while scale > 1 and SSD1306.text_width(text, scale) > max_px:
        scale -= 1
    return scale


def draw_reading(oled, temp, humi):
    """把一次读数画到缓冲区（还没推给屏幕）。"""
    oled.clear()

    # 顶部标签
    oled.draw_text(0, ROW_HEADER_Y, "TEMP", 1)
    oled.draw_text_right(oled.width, ROW_HEADER_Y, "AHT10", 1)

    # 温度
    temp_text = "%.1f" % temp
    scale = fit_scale(temp_text, UNIT_X - 2)
    oled.draw_text(0, ROW_TEMP_Y, temp_text, scale)
    oled.draw_text(UNIT_X, ROW_TEMP_Y + 4, "C", 2)

    # 湿度
    oled.draw_text(0, ROW_HUMI_LABEL_Y, "HUMI", 1)
    humi_text = "%.1f" % humi
    scale = fit_scale(humi_text, UNIT_X - 2)
    oled.draw_text(0, ROW_HUMI_Y, humi_text, scale)
    oled.draw_text(UNIT_X, ROW_HUMI_Y + 4, "%", 2)


def draw_error(oled, title, detail=""):
    """出错时用一个明确的画面代替数字，比留着旧数据更不容易误判。"""
    oled.clear()
    oled.draw_text_center(6, title, 2)
    oled.draw_text_center(30, detail[:21], 1)
    oled.draw_text_center(44, "bus=%d" % CONFIG["bus"], 1)
    oled.draw_text_center(54, "run i2cscan.py", 1)


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="AHT10 温湿度 -> SSD1306 OLED",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--bus", type=int, default=CONFIG["bus"],
                        help="I2C 总线编号")
    parser.add_argument("--oled-addr", type=lambda s: int(s, 0),
                        default=CONFIG["oled_addr"], help="OLED 地址")
    parser.add_argument("--aht10-addr", type=lambda s: int(s, 0),
                        default=CONFIG["aht10_addr"], help="AHT10 地址")
    parser.add_argument("--interval", type=float, default=CONFIG["interval"],
                        help="读取间隔（秒）")
    parser.add_argument("--contrast", type=lambda s: int(s, 0),
                        default=CONFIG["contrast"], help="亮度 0-255")
    parser.add_argument("--once", action="store_true",
                        help="只读一次画一屏，然后退出")
    parser.add_argument("--list", action="store_true",
                        help="列出系统里的 I2C 总线")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv if argv is not None else sys.argv[1:])

    if args.list:
        found = list_buses()
        if found:
            print("系统里有这些 I2C 总线：")
            for num in found:
                print("  /dev/i2c-%d" % num)
        else:
            print("一个 /dev/i2c-N 都没有。")
            print("内核里 CONFIG_I2C_CHARDEV 没开，或者所有总线都是 disabled。")
        return 0

    CONFIG["bus"] = args.bus
    CONFIG["interval"] = args.interval

    signal.signal(signal.SIGINT, _on_signal)
    signal.signal(signal.SIGTERM, _on_signal)

    print("AHT10 + SSD1306")
    print("  总线   : /dev/i2c-%d" % args.bus)
    print("  OLED   : 0x%02X" % args.oled_addr)
    print("  AHT10  : 0x%02X" % args.aht10_addr)

    # --- 打开总线 ---
    try:
        bus = I2CBus(args.bus)
    except I2CError as exc:
        print("\n[失败] %s" % exc)
        return 1

    # --- 先把两个设备都探一遍 ---
    # 这样出错时能立刻告诉你是"设备没接上"还是"程序写错了"，
    # 省得盯着黑屏猜。
    problems = []
    if not bus.probe(args.oled_addr):
        problems.append("OLED    0x%02X 没应答" % args.oled_addr)
    if not bus.probe(args.aht10_addr):
        problems.append("AHT10   0x%02X 没应答" % args.aht10_addr)

    if problems:
        print("\n[失败] 总线上没找到设备：")
        for line in problems:
            print("  - %s" % line)
        print("\n正在扫描 /dev/i2c-%d 上所有地址……" % args.bus)
        found = bus.scan()
        if found:
            print("  扫到：" + "  ".join("0x%02X" % a for a in found))
        else:
            print("  什么都没扫到。")
            print("  检查：模块供电、SDA/SCL 有没有接反、上拉电阻。")
        bus.close()
        return 1

    # --- 初始化两个设备 ---
    oled = SSD1306(bus, args.oled_addr)
    oled.contrast(args.contrast)

    try:
        sensor = AHT10(bus, args.aht10_addr)
        sensor.begin()
    except AHT10Error as exc:
        print("\n[失败] AHT10 初始化失败：%s" % exc)
        draw_error(oled, "SENSOR", "init failed")
        oled.show()
        bus.close()
        return 1

    print("\n初始化完成，开始刷新。按 Ctrl+C 退出。\n")

    # --- 主循环 ---
    failures = 0
    index = 0

    while _running:
        index += 1
        try:
            temp, humi = sensor.read()
            draw_reading(oled, temp, humi)
            oled.show()
            failures = 0
            print("[%4d]  温度 %6.2f °C    湿度 %6.2f %%" % (index, temp, humi))

        except I2CError as exc:
            failures += 1
            print("[%4d]  读取出错（连续第 %d 次）：%s" % (index, failures, exc))
            if failures >= 3:
                draw_error(oled, "I2C ERR", "check wiring")
                try:
                    oled.show()
                except I2CError:
                    pass
                # 出错多了就重新初始化，很多偶发问题能自愈
                try:
                    sensor.begin()
                    failures = 0
                except I2CError:
                    pass

        if args.once:
            break

        # 把等待切成小段，这样按 Ctrl+C 能马上响应
        slept = 0.0
        while _running and slept < args.interval:
            time.sleep(0.1)
            slept += 0.1

    print("\n退出。")
    try:
        oled.clear()
        oled.show()
    except I2CError:
        pass
    bus.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())