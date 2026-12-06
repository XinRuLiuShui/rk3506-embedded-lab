# -*- coding: utf-8 -*-
"""
ssd1306.py —— 0.96 寸 OLED（SSD1306 控制器）驱动

屏幕是 128x64 单色，1 表示亮、0 表示暗。

显存怎么组织的？
    控制器把屏幕切成 8 个"页"（page），每页 8 行像素高。
    每页有 128 个字节，一个字节管一列上的 8 个像素，
    **最低位在最上面**。所以缓冲区就是 8 x 128 = 1024 字节：

        buf[page * 128 + x]  的第 n 位  →  坐标 (x, page*8 + n)

    往里画的时候改这个 bytearray，画完了调用 show() 一次性推给屏幕。
    这样中间过程不会闪，也不会看到画了一半的画面。
"""

import font5x7
from i2cbus import I2CError

# SSD1306 的命令字
_DISPLAY_OFF = 0xAE
_DISPLAY_ON = 0xAF
_SET_CONTRAST = 0x81
_ENTIRE_DISPLAY_ON = 0xA5
_ENTIRE_DISPLAY_RAM = 0xA4
_NORMAL_DISPLAY = 0xA6
_INVERT_DISPLAY = 0xA7

# 控制字节：告诉屏幕"后面跟的是命令"还是"后面跟的是显存数据"
_CTRL_CMD = 0x00
_CTRL_DATA = 0x40


class SSD1306Error(I2CError):
    pass


class SSD1306(object):
    """SSD1306 OLED 屏幕。

        oled = SSD1306(bus, addr=0x3C)
        oled.clear()
        oled.draw_text(0, 0, "Hello", scale=2)
        oled.show()
    """

    def __init__(self, bus, addr=0x3C, width=128, height=64, chunk=16):
        self.bus = bus
        self.addr = addr
        self.width = width
        self.height = height
        self.pages = height // 8

        # 一次 I2C 传输最多发多少字节显存数据。
        # 16 是保守值：有些 I2C 控制器（包括 Rockchip 的部分型号）
        # 单次传输长度有限制，超了会报 EIO/EREMOTEIO。
        # 如果你的板子跑得很稳，可以试着调大到 32 加快刷新。
        self.chunk = chunk

        self.buf = bytearray(self.width * self.pages)

        self.bus.set_addr(self.addr)
        self._init_display()

    # ---------- 底层传输 ----------

    def _cmd(self, *cmds):
        self.bus.set_addr(self.addr)
        self.bus.write(bytes([_CTRL_CMD]) + bytes(cmds))

    def _data(self, buf):
        self.bus.set_addr(self.addr)
        n = self.chunk
        for i in range(0, len(buf), n):
            self.bus.write(bytes([_CTRL_DATA]) + bytes(buf[i:i + n]))

    def _init_display(self):
        """上电初始化序列。顺序和参数都按 SSD1306 手册来，不要随意调换。"""
        if self.height == 32:
            multiplex, compins = 0x1F, 0x02
        else:
            multiplex, compins = 0x3F, 0x12

        self._cmd(
            _DISPLAY_OFF,

            0x20, 0x00,          # 寻址模式 = 水平寻址（写完一页自动跳下一页）
            0xB0,                # 起始页 = 0
            0xC8,                # COM 扫描方向：反向（屏幕上下不颠倒）
            0x00,                # 列地址低位 = 0
            0x10,                # 列地址高位 = 0
            0x40,                # 起始行 = 0

            0x81, 0xCF,          # 对比度
            0xA1,                # 段重映射（屏幕左右不镜像）
            _NORMAL_DISPLAY,
            0xA8, multiplex,     # 复用率 = 屏高
            0xA4,                # 显示内容跟随显存（不是全亮）
            0xD3, 0x00,          # 显示偏移 = 0
            0xD5, 0x80,          # 时钟分频
            0xD9, 0xF1,          # 预充电周期
            0xDA, compins,       # COM 引脚配置
            0xDB, 0x40,          # VCOMH 电平
            0x8D, 0x14,          # 电荷泵使能（模块内部升压，必须开）
            0x2E,                # 关闭滚动

            _DISPLAY_ON,
        )
        self.clear()
        self.show()

    # ---------- 显示控制 ----------

    def power(self, on):
        self._cmd(_DISPLAY_ON if on else _DISPLAY_OFF)

    def contrast(self, value):
        """亮度，0-255。夜里嫌刺眼可以调低。"""
        value = max(0, min(255, int(value)))
        self._cmd(_SET_CONTRAST, value)

    def invert(self, on):
        """反色显示（黑底白字 <-> 白底黑字）。"""
        self._cmd(_INVERT_DISPLAY if on else _NORMAL_DISPLAY)

    def show(self):
        """把整个缓冲区推给屏幕。"""
        self._cmd(0x21, 0, self.width - 1)     # 列地址范围
        self._cmd(0x22, 0, self.pages - 1)     # 页地址范围
        self._data(self.buf)

    # ---------- 画图 ----------

    def clear(self, on=0):
        """清屏。on=1 就是整屏点亮。"""
        fill = 0xFF if on else 0x00
        for i in range(len(self.buf)):
            self.buf[i] = fill

    def set_pixel(self, x, y, on=1):
        """点亮或熄灭一个像素。超出屏幕范围的坐标会被安静地忽略。"""
        if x < 0 or x >= self.width or y < 0 or y >= self.height:
            return
        index = (y >> 3) * self.width + x
        bit = 1 << (y & 7)
        if on:
            self.buf[index] |= bit
        else:
            self.buf[index] &= ~bit & 0xFF

    def get_pixel(self, x, y):
        if x < 0 or x >= self.width or y < 0 or y >= self.height:
            return 0
        return 1 if self.buf[(y >> 3) * self.width + x] & (1 << (y & 7)) else 0

    def fill_rect(self, x, y, w, h, on=1):
        for yy in range(y, y + h):
            if yy < 0 or yy >= self.height:
                continue
            for xx in range(x, x + w):
                self.set_pixel(xx, yy, on)

    def rect(self, x, y, w, h, on=1):
        self.hline(x, y, w, on)
        self.hline(x, y + h - 1, w, on)
        self.vline(x, y, h, on)
        self.vline(x + w - 1, y, h, on)

    def hline(self, x, y, w, on=1):
        for xx in range(x, x + w):
            self.set_pixel(xx, y, on)

    def vline(self, x, y, h, on=1):
        for yy in range(y, y + h):
            self.set_pixel(x, yy, on)

    def bitmap(self, x, y, rows, scale=1, on=1):
        """画一块自定义的点阵。rows 是字符串列表，'1' 亮 '#' 也当亮。"""
        for ry, row in enumerate(rows):
            for rx, ch in enumerate(row):
                if ch in ("1", "#", "*"):
                    self.fill_rect(x + rx * scale, y + ry * scale, scale, scale, on)

    # ---------- 画字 ----------

    def draw_char(self, x, y, ch, scale=1):
        """画一个字符，返回下一个字符该开始的 x 坐标。"""
        rows = font5x7.glyph(ch)
        for ry, row in enumerate(rows):
            for rx, bit in enumerate(row):
                if bit:
                    self.fill_rect(x + rx * scale, y + ry * scale, scale, scale, 1)
        return x + (font5x7.WIDTH + font5x7.GAP) * scale

    def draw_text(self, x, y, text, scale=1):
        """画一段文字，返回画完之后的 x 坐标（方便接着往后排）。"""
        for ch in text:
            x = self.draw_char(x, y, ch, scale)
        return x

    def draw_text_right(self, x_right, y, text, scale=1):
        """右对齐：让文字的右边缘落在 x_right。"""
        width = font5x7.text_width(text, scale)
        self.draw_text(x_right - width, y, text, scale)
        return x_right - width

    def draw_text_center(self, y, text, scale=1):
        """水平居中。"""
        width = font5x7.text_width(text, scale)
        x = max(0, (self.width - width) // 2)
        self.draw_text(x, y, text, scale)
        return x

    @staticmethod
    def text_width(text, scale=1):
        return font5x7.text_width(text, scale)