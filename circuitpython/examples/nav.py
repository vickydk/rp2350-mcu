# Turn-by-turn display. The phone/PC sends one JSON line per update:
#   {"m": "left", "d": 150, "s": "Jl. Sudirman"}
#   {"m": "roundabout", "a": 90, "d": 300, "s": "Exit 2"}
#   {"m": "arrive", "d": 0, "s": "Home"}
# m: straight, slight_left, left, sharp_left, slight_right, right,
#    sharp_right, uturn, roundabout (a = exit angle: 0 straight on,
#    90 right, -90 left), arrive.   d: metres.   s: street (optional).
#
# SOURCE "usb": test with  python3 tools/send_nav.py /dev/cu.usbmodem*
# SOURCE "uart": BLE-UART module (HM-10, JDY-23...) on GP0 (TX) / GP1 (RX).
#
#   tools/deploy.sh nav
import json
import math

import board
import displayio
import rp2350lcd
from linereader import LineReader
from ui import Text, poly, circle, thick_line, arc_band, BLACK, WHITE, GREY, CYAN, GREEN, DARK

SOURCE = "usb"
UART_BAUD = 9600

ANGLES = {"straight": 0, "slight_left": -45, "left": -90, "sharp_left": -135,
          "slight_right": 45, "right": 90, "sharp_right": 135}
D2R = math.pi / 180
W = 18          # arrow line width
ARROW = WHITE

display = rp2350lcd.display()
root = displayio.Group()
root.append(circle(120, 120, 119, GREY))
root.append(circle(120, 120, 117, BLACK))
arrow = displayio.Group()
root.append(arrow)
dist = Text(9, 120, 36, WHITE, scale=3)
street = Text(22, 120, 204, CYAN)
root.append(dist)
root.append(street)
display.root_group = root


def pt(cx, cy, r, ang):
    a = (ang - 90) * D2R
    return cx + r * math.cos(a), cy + r * math.sin(a)


def line(x0, y0, x1, y1, c=ARROW, w=W):
    arrow.append(poly(thick_line(x0, y0, x1, y1, w), c))
    arrow.append(circle(x1, y1, w // 2, c))


def head(x, y, ang, c=ARROW):
    tip = pt(x, y, 34, ang)
    left = pt(x, y, 26, ang - 90)
    right = pt(x, y, 26, ang + 90)
    arrow.append(poly([tip, left, right], c))


def draw_turn(ang):
    cx, cy = 120, 115
    line(cx, 178, cx, cy)
    ex, ey = pt(cx, cy, 42, ang)
    line(cx, cy, ex, ey)
    head(ex, ey, ang)


def draw_uturn():
    line(150, 178, 150, 100)
    arrow.append(poly(arc_band(120, 100, 21, 39, -90, 90), ARROW))
    line(90, 100, 90, 125)
    head(90, 125, 180)


def draw_roundabout(exit_ang):
    arrow.append(circle(120, 118, 34, ARROW))
    arrow.append(circle(120, 118, 26, BLACK))
    line(120, 180, 120, 152, w=14)
    sx, sy = pt(120, 118, 30, exit_ang)
    ex, ey = pt(120, 118, 58, exit_ang)
    line(sx, sy, ex, ey, w=14)
    head(ex, ey, exit_ang)


def draw_arrive():
    arrow.append(circle(120, 112, 42, GREEN))
    arrow.append(poly([(96, 112), (114, 132), (146, 94), (140, 88), (114, 120), (102, 106)], BLACK))


def fmt_dist(d):
    if d >= 1000:
        return "%.1f km" % (d / 1000)
    return "%d m" % (round(d / 10) * 10 if d >= 100 else d)


def show(msg):
    while len(arrow):
        arrow.pop()
    m = msg.get("m", "straight")
    d = float(msg.get("d", 0))
    if m == "arrive":
        draw_arrive()
    elif m == "uturn":
        draw_uturn()
    elif m == "roundabout":
        draw_roundabout(float(msg.get("a", 0)))
    else:
        draw_turn(ANGLES.get(m, 0))
    dist.text = fmt_dist(d)
    dist.color = GREEN if d < 50 else WHITE
    street.text = msg.get("s", "")


show({"m": "straight", "d": 0, "s": "waiting for phone"})

if SOURCE == "uart":
    import busio
    reader = LineReader(busio.UART(board.GP0, board.GP1, baudrate=UART_BAUD, timeout=0))
else:
    reader = LineReader()

while True:
    for ln in reader.lines():
        try:
            show(json.loads(ln))
            print("ok", ln)
        except (ValueError, AttributeError, TypeError) as e:
            print("bad line:", ln, e)
