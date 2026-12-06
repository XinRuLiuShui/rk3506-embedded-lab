#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
multi_sensor.py —— 在 SSD1306 上循环显示四页：

    1/4  AHT20  温度 / 湿度
    2/4  BH1750 光照
    3/4  SGP30  eCO2 / TVOC
    4/4  汇总

运行：
    python3 multi_sensor.py
    python3 multi_sensor.py --once
    python3 multi_sensor.py --interval 3

前提：
    - OLED      0x3C  /dev/i2c-0
    - AHT20     0x38
    - BH1750    0x23（或 0x5C，自动探测）
    - SGP30     0x58
"""

import argparse
import signal
import sys
import time

from i2cbus import I2CBus, I2CError
from ssd1306 import SSD1306
from aht10 import AHT10
from bh1750 import BH1750
from sgp30 import SGP30

CONFIG = {
    "bus": 0,
    "oled_addr": 0x3C,
    "aht_addr": 0x38,
    "bh_addr": None,     # None = 自动探测 0x23 / 0x5C
    "sgp_addr": 0x58,
    "interval": 4.0,     # 每页停留秒数
}

_running = True


def _on_signal(signum, frame):
    global _running
    _running = False


def short_error(exc):
    if exc is None:
        return ""
    return str(exc).replace("\n", " ")[:21]


def sleep_slice(seconds):
    """把等待切成小段，Ctrl+C 可以立即响应。"""
    end = time.time() + seconds
    while _running and time.time() < end:
        time.sleep(0.1)


# ============================================================
#  四个页面
# ============================================================

def show_aht(oled, data, err):
    oled.clear()
    oled.draw_text(0, 0, "1/4  AHT20", 1)

    if data is None:
        oled.draw_text_center(24, "ERROR", 2)
        oled.draw_text_center(44, short_error(err), 1)
    else:
        temp, humi = data
        oled.draw_text(0, 12, "TEMP", 1)
        oled.draw_text(0, 21, "%.1f" % temp, 3)
        oled.draw_text(96, 27, "C", 2)

        oled.draw_text(0, 44, "HUMI", 1)
        oled.draw_text(0, 50, "%.1f" % humi, 2)
        oled.draw_text(96, 51, "%", 2)

    oled.show()


def show_bh(oled, lux, err):
    oled.clear()
    oled.draw_text(0, 0, "2/4  BH1750", 1)

    if lux is None:
        oled.draw_text_center(24, "ERROR", 2)
        oled.draw_text_center(44, short_error(err), 1)
    else:
        oled.draw_text(0, 14, "LIGHT", 1)
        oled.draw_text(0, 26, "%.0f" % lux, 3)
        oled.draw_text(96, 32, "lx", 2)

    oled.show()


def show_sgp(oled, data, err):
    oled.clear()
    oled.draw_text(0, 0, "3/4  SGP30", 1)

    if data is None:
        oled.draw_text_center(24, "ERROR", 2)
        oled.draw_text_center(44, short_error(err), 1)
    else:
        eco2, tvoc = data
        oled.draw_text(0, 11, "eCO2", 1)
        oled.draw_text(0, 19, "%d" % eco2, 2)
        oled.draw_text(96, 23, "ppm", 1)

        oled.draw_text(0, 37, "TVOC", 1)
        oled.draw_text(0, 45, "%d" % tvoc, 2)
        oled.draw_text(96, 49, "ppb", 1)

    oled.show()


def show_summary(oled, state, errors):
    oled.clear()
    oled.draw_text(0, 0, "4/4  ALL", 1)

    if state["aht"] is not None:
        temp, humi = state["aht"]
        line = "T %5.1fC  H %4.1f%%" % (temp, humi)
    else:
        line = "T  --.-C  H --.-%"

    lux = state["bh"]
    light = "L %d lx" % lux if lux is not None else "L --- lx"

    if state["sgp"] is not None:
        eco2, tvoc = state["sgp"]
        co2 = "CO2 %d ppm" % eco2
        tvoc_line = "TVOC %d ppb" % tvoc
    else:
        co2 = "CO2 ---- ppm"
        tvoc_line = "TVOC ---- ppb"

    oled.draw_text(0, 10, line, 1)
    oled.draw_text(0, 22, light, 1)
    oled.draw_text(0, 34, co2, 1)
    oled.draw_text(0, 46, tvoc_line, 1)
    oled.show()


# ============================================================
#  主流程
# ============================================================

def read_sensor(fn, name):
    try:
        return fn(), None
    except Exception as exc:
        print("[%s] %s" % (name, exc))
        return None, exc


def one_cycle(oled, aht, bh, sgp, interval):
    state = {"aht": None, "bh": None, "sgp": None}
    errors = {"aht": None, "bh": None, "sgp": None}

    if aht is None:
        errors["aht"] = "AHT20 未初始化"
    else:
        state["aht"], errors["aht"] = read_sensor(aht.read, "AHT20")
        if state["aht"] is not None:
            print("AHT20: %.2f C, %.2f %%" % state["aht"])
    show_aht(oled, state["aht"], errors["aht"])
    sleep_slice(interval)
    if not _running:
        return

    if bh is None:
        errors["bh"] = "BH1750 未初始化"
    else:
        state["bh"], errors["bh"] = read_sensor(bh.read, "BH1750")
        if state["bh"] is not None:
            print("BH1750: %.1f lx" % state["bh"])
    show_bh(oled, state["bh"], errors["bh"])
    sleep_slice(interval)
    if not _running:
        return

    if sgp is None:
        errors["sgp"] = "SGP30 未初始化"
    else:
        state["sgp"], errors["sgp"] = read_sensor(sgp.read, "SGP30")
        if state["sgp"] is not None:
            print("SGP30: eCO2=%d ppm, TVOC=%d ppb" % state["sgp"])
    show_sgp(oled, state["sgp"], errors["sgp"])
    sleep_slice(interval)
    if not _running:
        return

    show_summary(oled, state, errors)
    sleep_slice(interval)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="AHT20 / BH1750 / SGP30 循环显示",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--bus", type=int, default=CONFIG["bus"])
    parser.add_argument("--interval", type=float, default=CONFIG["interval"])
    parser.add_argument("--once", action="store_true",
                        help="跑完一轮四页就退出")
    args = parser.parse_args(argv)

    global _running
    _running = True
    signal.signal(signal.SIGINT, _on_signal)
    signal.signal(signal.SIGTERM, _on_signal)

    try:
        bus = I2CBus(args.bus)
        oled = SSD1306(bus, CONFIG["oled_addr"])
    except I2CError as exc:
        print("OLED 初始化失败：%s" % exc)
        return 1

    oled.contrast(0xCF)

    aht = bh = sgp = None

    try:
        aht = AHT10(bus, CONFIG["aht_addr"])
        aht.begin()
        print("AHT20 初始化完成（命令 0x%02X）" % aht.init_cmd)
    except Exception as exc:
        print("AHT20 初始化失败：%s" % exc)

    try:
        bh = BH1750(bus, CONFIG["bh_addr"])
        print("BH1750 初始化完成（0x%02X）" % bh.addr)
    except Exception as exc:
        print("BH1750 初始化失败：%s" % exc)

    try:
        sgp = SGP30(bus, CONFIG["sgp_addr"])
        sgp.begin()
        print("SGP30 初始化完成（0x%02X）" % sgp.addr)
    except Exception as exc:
        print("SGP30 初始化失败：%s" % exc)

    print("开始循环显示，Ctrl+C 退出。")

    while _running:
        one_cycle(oled, aht, bh, sgp, args.interval)
        if args.once:
            break

    try:
        oled.clear()
        oled.show()
    except I2CError:
        pass
    bus.close()
    print("退出。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
