# Minimal GC9A01A driver for MicroPython with a full-screen framebuffer.
#
# The panel wants RGB565 big-endian. MicroPython's framebuf stores RGB565
# little-endian, so colours are pre-byte-swapped by color(). The result is
# that self.buffer is already in panel byte order, so raw big-endian RGB565
# files (made by tools/img2rgb565.py) can be read straight into it.

import framebuf
import time
from machine import Pin, PWM

WIDTH = 240
HEIGHT = 240


def color(r, g, b):
    c = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
    return ((c & 0xFF) << 8) | (c >> 8)


BLACK = color(0, 0, 0)
WHITE = color(255, 255, 255)
RED = color(255, 0, 0)
GREEN = color(0, 255, 0)
BLUE = color(0, 0, 255)
YELLOW = color(255, 220, 0)
ORANGE = color(255, 120, 0)
CYAN = color(0, 220, 255)
GREY = color(90, 90, 90)

# Memory access control (orientation). 0x08 = BGR, normal.
# If the image is mirrored or upside down, try: 0x48 (mirror X),
# 0x88 (mirror Y), 0xC8 (rotate 180), 0x28 / 0xE8 (rotate 90 / 270).
MADCTL = 0x08

# Vendor init sequence (same as Waveshare's LCD_1in28 demo).
_INIT = (
    (0xEF, b""), (0xEB, b"\x14"), (0xFE, b""), (0xEF, b""), (0xEB, b"\x14"),
    (0x84, b"\x40"), (0x85, b"\xFF"), (0x86, b"\xFF"), (0x87, b"\xFF"),
    (0x88, b"\x0A"), (0x89, b"\x21"), (0x8A, b"\x00"), (0x8B, b"\x80"),
    (0x8C, b"\x01"), (0x8D, b"\x01"), (0x8E, b"\xFF"), (0x8F, b"\xFF"),
    (0xB6, b"\x00\x20"),
    (0x36, bytes((MADCTL,))),  # orientation, see MADCTL above
    (0x3A, b"\x05"),          # 16 bits per pixel
    (0x90, b"\x08\x08\x08\x08"), (0xBD, b"\x06"), (0xBC, b"\x00"),
    (0xFF, b"\x60\x01\x04"), (0xC3, b"\x13"), (0xC4, b"\x13"), (0xC9, b"\x22"),
    (0xBE, b"\x11"), (0xE1, b"\x10\x0E"), (0xDF, b"\x21\x0C\x02"),
    (0xF0, b"\x45\x09\x08\x08\x26\x2A"), (0xF1, b"\x43\x70\x72\x36\x37\x6F"),
    (0xF2, b"\x45\x09\x08\x08\x26\x2A"), (0xF3, b"\x43\x70\x72\x36\x37\x6F"),
    (0xED, b"\x1B\x0B"), (0xAE, b"\x77"), (0xCD, b"\x63"),
    (0x70, b"\x07\x07\x04\x0E\x0F\x09\x07\x08\x03"), (0xE8, b"\x34"),
    (0x62, b"\x18\x0D\x71\xED\x70\x70\x18\x0F\x71\xEF\x70\x70"),
    (0x63, b"\x18\x11\x71\xF1\x70\x70\x18\x13\x71\xF3\x70\x70"),
    (0x64, b"\x28\x29\xF1\x01\xF1\x00\x07"),
    (0x66, b"\x3C\x00\xCD\x67\x45\x45\x10\x00\x00\x00"),
    (0x67, b"\x00\x3C\x00\x00\x00\x01\x54\x10\x32\x98"),
    (0x74, b"\x10\x85\x80\x00\x00\x4E\x00"), (0x98, b"\x3E\x07"),
    (0x35, b""),              # tearing effect line on
    (0x21, b""),              # display inversion on (IPS panel)
)


class GC9A01(framebuf.FrameBuffer):
    def __init__(self, spi, dc, cs, rst, bl):
        self.width = WIDTH
        self.height = HEIGHT
        self.spi = spi
        self.dc = dc
        self.cs = cs
        self.rst = rst
        self.buffer = bytearray(WIDTH * HEIGHT * 2)
        super().__init__(self.buffer, WIDTH, HEIGHT, framebuf.RGB565)
        self._bl = PWM(Pin(bl))
        self._bl.freq(1000)
        self.cs(1)
        self._reset()
        for cmd, data in _INIT:
            self._cmd(cmd, data)
        self._cmd(0x11)           # sleep out
        time.sleep_ms(120)
        self._cmd(0x29)           # display on
        time.sleep_ms(20)
        self.fill(BLACK)
        self.show()
        self.backlight(80)

    def _reset(self):
        self.rst(1)
        time.sleep_ms(10)
        self.rst(0)
        time.sleep_ms(10)
        self.rst(1)
        time.sleep_ms(120)

    def _cmd(self, cmd, data=b""):
        self.cs(0)
        self.dc(0)
        self.spi.write(bytes((cmd,)))
        if data:
            self.dc(1)
            self.spi.write(data)
        self.cs(1)

    def backlight(self, percent):
        percent = max(0, min(100, percent))
        self._bl.duty_u16(percent * 65535 // 100)

    def _window(self, x0, y0, x1, y1):
        self._cmd(0x2A, bytes((x0 >> 8, x0 & 0xFF, x1 >> 8, x1 & 0xFF)))
        self._cmd(0x2B, bytes((y0 >> 8, y0 & 0xFF, y1 >> 8, y1 & 0xFF)))
        self.cs(0)
        self.dc(0)
        self.spi.write(b"\x2C")   # memory write
        self.dc(1)

    def show(self):
        """Push the whole framebuffer to the panel."""
        self._window(0, 0, WIDTH - 1, HEIGHT - 1)
        self.spi.write(self.buffer)
        self.cs(1)

    def blit_raw(self, x, y, w, h, data):
        """Send raw big-endian RGB565 pixels straight to a screen rectangle,
        bypassing the framebuffer (fast path for video frames)."""
        self._window(x, y, x + w - 1, y + h - 1)
        self.spi.write(data)
        self.cs(1)

    def load_raw(self, path):
        """Read a 240x240 raw RGB565-BE file into the framebuffer."""
        with open(path, "rb") as f:
            f.readinto(self.buffer)

    def text_big(self, s, x, y, c, scale=2, center=False):
        """framebuf only has an 8x8 font; draw it scaled up."""
        w = len(s) * 8
        if center:
            x -= (w * scale) // 2
            y -= (8 * scale) // 2
        buf = bytearray((w * 8 + 7) // 8 if w else 1)
        fb = framebuf.FrameBuffer(buf, w, 8, framebuf.MONO_HLSB)
        fb.fill(0)
        fb.text(s, 0, 0, 1)
        for py in range(8):
            for px in range(w):
                if fb.pixel(px, py):
                    self.fill_rect(x + px * scale, y + py * scale, scale, scale, c)
