# Shows map images streamed from the Mac/phone over the USB "data" port
# (enabled by boot.py), with your position arrow, the next turn (arrow +
# distance, e.g. "left 100 m", or "straight 500 m") and the STRAOUR logo on top.
#
#   tools/deploy.sh mapbox_live
#   .venv/bin/python tools/mapbox_map.py live        (simulated ride, Mapbox images)
#   .venv/bin/python tools/mapbox_map.py test        (local test pattern, no token)
#
# Frame format on the data port:
#   b"MC", width u16, height u16, heading u16 (degrees), maneuver u8, metres u16,
#   then width*height RGB565 pixels, little-endian.
#   maneuver: 0 straight, 1 slight left, 2 left, 3 sharp left, 4 slight right,
#   5 right, 6 sharp right, 7 U-turn, 8 roundabout, 255 none.
#   (b"MB" frames without the maneuver fields still work and show the heading.)

import math
import struct
import time

import bitmaptools
import displayio
import rp2350lcd
import usb_cdc
from ui import Text, poly, circle, rect, thick_line, arc_band, WHITE, GREY, ORANGE, BLACK, CYAN, GREEN

CX, CY = 120, 150          # must match MARKER_Y in tools/mapbox_map.py
# STRAOUR brand colours (straour/lib/core/theme/app_theme.dart)
BRAND_ORANGE = 0xFC5200
BRAND_BLACK = 0x000000
W = H = 240

data = usb_cdc.data
if data is None:
    raise RuntimeError("USB data port is off: copy circuitpython/boot.py to the board and press RESET")
data.timeout = 2

display = rp2350lcd.display(auto_refresh=False)
bmp = displayio.Bitmap(W, H, 65536)
shader = displayio.ColorConverter(input_colorspace=displayio.Colorspace.RGB565)
root = displayio.Group()
root.append(displayio.TileGrid(bmp, pixel_shader=shader))
root.append(poly([(CX, CY - 16), (CX + 12, CY + 12), (CX, CY + 5), (CX - 12, CY + 12)], BRAND_BLACK))
root.append(poly([(CX, CY - 13), (CX + 9, CY + 9), (CX, CY + 3), (CX - 9, CY + 9)], BRAND_ORANGE))
LOGO = "/straour_logo.bin"      # made by tools/make_logo.py, copied by tools/deploy.sh
LOGO_BOTTOM = 224                # bottom edge of the logo; the round screen is ~130 px wide there


def load_logo(path):
    """Palette bitmap with index 0 transparent: b"LG", w, h, n, palette RGB x n, indices."""
    try:
        with open(path, "rb") as f:
            d = f.read()
    except OSError:
        return None
    if d[:2] != b"LG":
        return None
    w, h, n = struct.unpack("<HHB", d[2:7])
    pal = displayio.Palette(n)
    for i in range(n):
        r, g, b = d[7 + 3 * i: 10 + 3 * i]
        pal[i] = (r << 16) | (g << 8) | b
    pal.make_transparent(0)
    bm = displayio.Bitmap(w, h, n)
    off = 7 + 3 * n
    for y in range(h):
        row = off + y * w
        for x in range(w):
            v = d[row + x]
            if v:
                bm[x, y] = v
    return displayio.TileGrid(bm, pixel_shader=pal, x=(W - w) // 2, y=LOGO_BOTTOM - h)


logo = load_logo(LOGO)
if logo:
    root.append(logo)
# ---------- turn instruction (top): no background, so the map stays visible ----------
IX, IY = 86, 44            # centre of the turn icon
OUTLINE = 2                # black edge around the orange arrow, for contrast on any map colour


class OutlinedText(displayio.Group):
    """Text with a black outline: four dark copies offset around the main text."""

    def __init__(self, n, cx, cy, color, scale=2):
        super().__init__()
        self.parts = [Text(n, cx + dx, cy + dy, BRAND_BLACK, scale=scale)
                      for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2))]
        self.main = Text(n, cx, cy, color, scale=scale)
        for t in self.parts + [self.main]:
            self.append(t)

    def set(self, text, color):
        for t in self.parts + [self.main]:
            t.text = text
        self.main.color = color


turn = displayio.Group()
icon = displayio.Group()
turn.append(icon)
dist_txt = OutlinedText(6, 152, 44, WHITE)
turn.append(dist_txt)
turn.hidden = True
root.append(turn)
hdg_txt = Text(8, 120, 22, WHITE, scale=2)     # only for old "MB" frames
status = Text(20, 120, 120, CYAN)
root.append(hdg_txt)
root.append(status)
display.root_group = root
status.text = "waiting for map..."
display.refresh()

D2R = math.pi / 180
TURN_ANGLE = {1: -45, 2: -90, 3: -135, 4: 45, 5: 90, 6: 135}


def pt(x, y, r, ang):
    a = (ang - 90) * D2R
    return x + r * math.cos(a), y + r * math.sin(a)


def shapes(code, c, e):
    """Append the icon for `code` in colour c; e > 0 draws it fatter (the outline pass)."""
    w = 6 + 2 * e

    def seg(x0, y0, x1, y1):
        icon.append(poly(thick_line(x0, y0, x1, y1, w), c))
        icon.append(circle(x1, y1, w // 2, c))

    def head(x, y, ang, half=8):
        bx, by = pt(x, y, e, ang + 180)             # outline pass: start a little further back
        icon.append(poly([pt(x, y, 10 + 1.5 * e, ang), pt(bx, by, half + e, ang - 90),
                          pt(bx, by, half + e, ang + 90)], c))

    if code == 0:                                   # straight on
        seg(IX, IY + 18, IX, IY - 6)
        head(IX, IY - 6, 0)
    elif code in (3, 6):                            # sharp turn: bend high, long arm back down
        ang = TURN_ANGLE[code]
        seg(IX, IY + 18, IX, IY - 8)
        ex, ey = pt(IX, IY - 8, 16, ang)
        seg(IX, IY - 8, ex, ey)
        head(ex, ey, ang, half=7)
    elif code in TURN_ANGLE:
        ang = TURN_ANGLE[code]
        seg(IX, IY + 18, IX, IY + 2)
        ex, ey = pt(IX, IY + 2, 11, ang)
        seg(IX, IY + 2, ex, ey)
        head(ex, ey, ang)
    elif code == 7:                                 # U-turn
        seg(IX + 7, IY + 18, IX + 7, IY - 2)
        icon.append(poly(arc_band(IX, IY - 2, 4 - e, 10 + e, -90, 90, steps=8), c))
        seg(IX - 7, IY - 2, IX - 7, IY + 6)
        head(IX - 7, IY + 6, 180)
    elif code == 8:                                 # roundabout: a ring with the map visible inside
        icon.append(poly(arc_band(IX, IY + 2, 5 - e, 10 + e, 0, 360, steps=20), c))
        seg(IX, IY + 20, IX, IY + 12)
        seg(IX, IY - 8, IX, IY - 12)
        head(IX, IY - 12, 0)


def draw_icon(code):
    while len(icon):
        icon.pop()
    shapes(code, BRAND_BLACK, OUTLINE)   # outline first...
    shapes(code, BRAND_ORANGE, 0)        # ...then the orange arrow on top


def fmt_dist(m):
    if m >= 1000:
        return "%.1fkm" % (m / 1000)
    return "%dm" % (round(m / 10) * 10 if m >= 50 else m)


DIRS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
frames = 0
t_report = time.monotonic()
shown_code = None


def sync():
    """Read until the b"MB"/b"MC" marker, so a half-sent frame can't shift everything."""
    prev = 0
    while True:
        b = data.read(1)
        if not b:
            return None
        if prev == 0x4D and b[0] in (0x42, 0x43):
            return b[0]
        prev = b[0]


while True:
    kind = sync()
    if kind is None:
        continue
    n = 9 if kind == 0x43 else 6
    rest = data.read(n)
    if len(rest) != n:
        continue
    if kind == 0x43:
        w, h, hdg, man, dist = struct.unpack("<HHHBH", rest)
    else:
        w, h, hdg = struct.unpack("<HHH", rest)
        man, dist = 255, 0
    if w != W or h != H:
        continue
    bitmaptools.readinto(bmp, data, 16, element_size=2)
    bmp.dirty()
    status.text = ""
    if man == 255:
        turn.hidden = True
        hdg_txt.text = "%03d %s" % (hdg % 360, DIRS[int(((hdg % 360) + 22.5) // 45) % 8])
    else:
        hdg_txt.text = ""
        turn.hidden = False
        if man != shown_code:
            draw_icon(man)
            shown_code = man
        dist_txt.set(fmt_dist(dist), BRAND_ORANGE if (man != 0 and dist < 50) else WHITE)
    display.refresh()
    data.write(b"K")           # ack: the Mac sends the next frame only after this
    frames += 1
    now = time.monotonic()
    if now - t_report >= 5:
        print("mapbox_live: %.1f frames/s" % (frames / (now - t_report)))
        frames, t_report = 0, now
