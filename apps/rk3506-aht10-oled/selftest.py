#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
selftest.py —— 在板子上跑的全链路自检

它按顺序检查每一层，**第一个不通的地方会告诉你怎么修**，
不用你从"屏幕不亮"一路猜到底。

跑法：
    python3 selftest.py          # 自动挑一条总线
    python3 selftest.py 1        # 指定 /dev/i2c-1
"""

import os
import sys
import time

from i2cbus import I2CBus, I2CError, list_buses

OLED_CANDIDATES = (0x3C, 0x3D)
AHT10_ADDR = 0x38

OK = "  [通过] "
NO = "  [失败] "
INFO = "  [信息] "

problems = []


def step(title):
    print()
    print("-" * 56)
    print(title)
    print("-" * 56)


def fail(msg, fix=None):
    print(NO + msg)
    if fix:
        for line in fix.splitlines():
            print("         " + line.strip())
    problems.append(msg)


# ============================================================
step("第 1 步：有哪些 I2C 总线")

buses = list_buses()
if not buses:
    fail("一个 /dev/i2c-N 都没有",
         """
         内核里的 CONFIG_I2C_CHARDEV 没开，或者所有总线都是 disabled。
         先执行 dmesg | grep -i i2c 看看内核认出了几条。
         """)
    sys.exit(1)

print(OK + "找到 " + ", ".join("/dev/i2c-%d" % n for n in buses))

if len(sys.argv) > 1:
    bus_num = int(sys.argv[1])
else:
    # 本板 EXP_I2C0 是实际引出的那条总线，优先使用 i2c0；
    # 如果不存在，再挑一条非 i2c2 的总线。
    if 0 in buses:
        bus_num = 0
    else:
        candidates = [n for n in buses if n != 2]
        bus_num = candidates[0] if candidates else buses[0]

print(INFO + "本次使用 /dev/i2c-%d" % bus_num)

if bus_num not in buses:
    fail("/dev/i2c-%d 不存在" % bus_num,
         """
         设备树里这条总线还没启用。
         看 设备树改动.md，然后重新编译内核并烧 boot 分区。
         """)
    sys.exit(1)

# ============================================================
step("第 2 步：打开总线并扫描")

try:
    bus = I2CBus(bus_num)
except I2CError as exc:
    fail("打不开 /dev/i2c-%d" % bus_num, str(exc))
    sys.exit(1)

print(OK + "总线已打开")

found = bus.scan()

if not found:
    fail("总线上什么都没扫到",
         """
         按顺序检查：
           1. 模块 VCC 是不是接了 3.3V（不要接 5V）
           2. SDA / SCL 有没有接反
           3. 排针引脚选对了吗（看原理图）
           4. 模块有没有自带上拉电阻，没有的话自己加 4.7k 到 3.3V
           5. 杜邦线是不是太长或者接触不良
         """)
    bus.close()
    sys.exit(1)

print(OK + "扫到 %d 个设备：" % len(found))
for addr in found:
    print("         0x%02X" % addr)

# ============================================================
step("第 3 步：OLED")

oled_addr = None
for addr in OLED_CANDIDATES:
    if addr in found:
        oled_addr = addr
        break

oled = None
if oled_addr is None:
    fail("没找到 OLED（期望 0x3C 或 0x3D）",
         """
         扫到了 %s。
         如果里面有 0x3C 或 0x3D 却没被认出来，说明本脚本的候选表要改；
         否则就是 OLED 没接好。
         """ % " ".join("0x%02X" % a for a in found))
else:
    try:
        from ssd1306 import SSD1306

        oled = SSD1306(bus, oled_addr)
        print(OK + "OLED 在 0x%02X，初始化完成" % oled_addr)

        # 画一个能一眼看出问题的图案：四角 + 边框 + 横条
        oled.clear()
        oled.rect(0, 0, oled.width, oled.height)
        oled.fill_rect(0, 0, 4, 4)
        oled.fill_rect(oled.width - 4, 0, 4, 4)
        oled.fill_rect(0, oled.height - 4, 4, 4)
        oled.fill_rect(oled.width - 4, oled.height - 4, 4, 4)
        oled.fill_rect(0, oled.height // 2 - 2, oled.width, 4)
        oled.draw_text_center(4, "SELFTEST", 1)
        oled.show()
        print(OK + "已画上测试图案")
        print(INFO + "现在看屏幕：应该有一圈边框、四个角块、中间一条横杠，")
        print("       上方写着 SELFTEST。")
    except I2CError as exc:
        fail("OLED 初始化失败", str(exc))

# ============================================================
step("第 4 步：AHT10 温湿度")

if AHT10_ADDR not in found:
    fail("没找到 AHT10（地址固定 0x38）",
         """
         扫到了 %s，里面没有 0x38。
         检查 AHT10 的 VCC / GND / SDA / SCL 四条线。
         """ % " ".join("0x%02X" % a for a in found))
else:
    try:
        from aht10 import AHT10

        sensor = AHT10(bus, AHT10_ADDR)
        sensor.begin()
        print(OK + "AHT10/AHT20 初始化完成（命令 0x%02X，已校准）"
              % sensor.init_cmd)

        print(INFO + "连读 3 次，每次间隔 2 秒：")
        readings = []
        for i in range(3):
            temp, humi = sensor.read()
            readings.append((temp, humi))
            print("         第 %d 次： 温度 %6.2f °C   湿度 %6.2f %%"
                  % (i + 1, temp, humi))
            if i < 2:
                time.sleep(2)

        temps = [t for t, _ in readings]
        humis = [h for _, h in readings]

        if not (-40.0 <= min(temps) and max(temps) <= 85.0):
            fail("温度超出 AHT10 量程（-40 ~ 85 °C）",
                 "数值 %s 不合理，传感器可能没焊好。" % temps)
        elif not (0.0 <= min(humis) and max(humis) <= 100.0):
            fail("湿度超出 0-100% 范围", "数值 %s 不合理。" % humis)
        elif max(temps) - min(temps) > 5.0:
            fail("三次读数跳动超过 5 °C",
                 "这通常不是真的温度变化，而是 I2C 通信不稳。\n"
                 "把 clock-frequency 降到 100000，杜邦线剪短试试。")
        else:
            print(OK + "读数稳定，数值在合理范围内")

            if oled is not None:
                oled.clear()
                oled.draw_text(0, 0, "TEMP", 1)
                oled.draw_text_right(oled.width, 0, "AHT10", 1)
                oled.draw_text(0, 9, "%.1f" % readings[-1][0], 3)
                oled.draw_text(76, 13, "C", 2)
                oled.draw_text(0, 33, "HUMI", 1)
                oled.draw_text(0, 42, "%.1f" % readings[-1][1], 3)
                oled.draw_text(76, 46, "%", 2)
                oled.show()
                print(INFO + "最后一次读数已经画到 OLED 上了")

    except I2CError as exc:
        fail("AHT10 读取失败", str(exc))

# ============================================================
step("汇总")

bus.close()

if problems:
    print("有 %d 项没通过：" % len(problems))
    for p in problems:
        print("   - " + p)
    print()
    print("上面每一项后面都写了怎么修。")
    sys.exit(1)

print("全部通过。")
print()
print("接下来可以直接跑：")
print("    python3 main.py")
print("或者装成开机自启：")
print("    在电脑上执行 ./deploy.sh install")
sys.exit(0)