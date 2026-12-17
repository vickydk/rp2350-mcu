# Small drawing helpers on top of displayio + vectorio, using only
# built-in modules (no library bundle needed).
import math

import displayio
import terminalio
import vectorio

FONT = terminalio.FONT
FW, FH = FONT.get_bounding_box()   # 6 x 12 pixels

BLACK = 0x000000
WHITE = 0xFFFFFF
GREY = 0x505050
DARK = 0x181818
ORANGE = 0xFF7800
CYAN = 0x00DCFF
YELLOW = 0xFFDC00
GREEN = 0x00E060
RED = 0xFF2020


def palette(color):
    p = displayio.Palette(1)
    p[0] = color
    return p


def poly(points, color):
    return vectorio.Polygon(pixel_shader=palette(color),
                            points=[(int(x), int(y)) for x, y in points], x=0, y=0)


def circle(cx, cy, r, color):
    return vectorio.Circle(pixel_shader=palette(color), radius=int(r), x=int(cx), y=int(cy))


def rect(x, y, w, h, color):
    return vectorio.Rectangle(pixel_shader=palette(color), width=int(w), height=int(h), x=int(x), y=int(y))


def thick_line(x0, y0, x1, y1, w):
    """Quad points for a line of width w."""
    dx, dy = x1 - x0, y1 - y0
    n = math.sqrt(dx * dx + dy * dy) or 1
    px, py = -dy / n * w / 2, dx / n * w / 2
    return [(x0 + px, y0 + py), (x1 + px, y1 + py), (x1 - px, y1 - py), (x0 - px, y0 - py)]


def arc_band(cx, cy, r_in, r_out, a0, a1, steps=16):
    """Polygon points of a ring segment; angles in degrees, 0 = up, clockwise."""
    outer, inner = [], []
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps - 90)
        c, s = math.cos(a), math.sin(a)
        outer.append((cx + r_out * c, cy + r_out * s))
        inner.append((cx + r_in * c, cy + r_in * s))
    return outer + inner[::-1]


class Text(displayio.Group):
    """A line of text in the built-in font, scaled, anchored at its centre."""

    def __init__(self, max_chars, cx, cy, color=WHITE, scale=1):
        super().__init__(scale=scale)
        self.max_chars, self.cx, self.cy, self.sc = max_chars, cx, cy, scale
        pal = displayio.Palette(2)
        pal[0] = 0
        pal[1] = color
        pal.make_transparent(0)
        self.palette = pal
        self.grid = displayio.TileGrid(FONT.bitmap, pixel_shader=pal, width=max_chars, height=1,
                                       tile_width=FW, tile_height=FH)
        self.append(self.grid)
        self._text = None
        self.text = ""

    @property
    def color(self):
        return self.palette[1]

    @color.setter
    def color(self, c):
        self.palette[1] = c

    @property
    def text(self):
        return self._text

    @text.setter
    def text(self, s):
        s = s[: self.max_chars]
        if s == self._text:
            return
        self._text = s
        space = FONT.get_glyph(32).tile_index
        for i in range(self.max_chars):
            g = FONT.get_glyph(ord(s[i])) if i < len(s) else None
            self.grid[i] = g.tile_index if g else space
        self.x = int(self.cx - len(s) * FW * self.sc / 2)
        self.y = int(self.cy - FH * self.sc / 2)
