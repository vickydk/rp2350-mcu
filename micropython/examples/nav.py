# Turn-by-turn navigation display. The board has no radio, so a phone/PC
# sends one JSON line per update and this only draws it:
#
#   {"m": "left", "d": 150, "s": "Jl. Sudirman"}
#   {"m": "roundabout", "a": 90, "d": 300, "s": "Exit 2"}
#   {"m": "arrive", "d": 0, "s": "Home"}
#
# m: straight, slight_left, left, sharp_left, slight_right, right,
#    sharp_right, uturn, roundabout (a = exit angle, 0 = straight on,
#    90 = right, -90 = left), arrive
# d: metres to the maneuver.  s: street name (optional).
#
# SOURCE = "usb" reads the USB serial port (test from a PC with
# tools/send_nav.py, or type lines into `mpremote run examples/nav.py`).
# SOURCE = "uart" reads a BLE-UART module (HM-10, JDY-23, ...) wired to
# GP0 (board TX -> module RX) and GP1 (board RX <- module TX), 3V3, GND.

import array
import json
import math

import board
from linereader import LineReader
from gc9a01 import color, BLACK, WHITE, GREY, CYAN, GREEN

SOURCE = "usb"
UART_BAUD = 9600

ANGLES = {"straight": 0, "slight_left": -45, "left": -90, "sharp_left": -135,
          "slight_right": 45, "right": 90, "sharp_right": 135}
D2R = math.pi / 180
ARROW = color(255, 255, 255)

lcd = board.display()


def thick(x0, y0, x1, y1, w, c):
    dx, dy = x1 - x0, y1 - y0
    n = math.sqrt(dx * dx + dy * dy) or 1
    px, py = -dy / n * w / 2, dx / n * w / 2
    pts = array.array("h", [int(x0 + px), int(y0 + py), int(x1 + px), int(y1 + py),
                            int(x1 - px), int(y1 - py), int(x0 - px), int(y0 - py)])
    lcd.poly(0, 0, pts, c, True)
    lcd.ellipse(int(x1), int(y1), w // 2, w // 2, c, True)


def head(x, y, ang, c):
    # arrowhead at (x, y) pointing along screen angle ang (0 = up)
    r = (ang - 90) * D2R
    l, wd = 34, 26
    tip = (x + l * math.cos(r), y + l * math.sin(r))
    bl = (x + wd * math.cos(r + math.pi / 2), y + wd * math.sin(r + math.pi / 2))
    br = (x + wd * math.cos(r - math.pi / 2), y + wd * math.sin(r - math.pi / 2))
    pts = array.array("h", [int(tip[0]), int(tip[1]), int(bl[0]), int(bl[1]), int(br[0]), int(br[1])])
    lcd.poly(0, 0, pts, c, True)


def turn_arrow(ang, c):
    cx, cy = 120, 110
    thick(cx, 175, cx, cy, 18, c)                       # stem from the bottom
    r = (ang - 90) * D2R
    ex, ey = cx + 45 * math.cos(r), cy + 45 * math.sin(r)
    thick(cx, cy, ex, ey, 18, c)
    head(ex, ey, ang, c)


def uturn(c):
    thick(150, 175, 150, 90, 18, c)
    lcd.ellipse(120, 90, 39, 39, c, True, 0b0011)       # top half ring
    lcd.ellipse(120, 90, 21, 21, BLACK, True, 0b0011)
    thick(90, 90, 90, 120, 18, c)
    head(90, 120, 180, c)


def roundabout(exit_ang, c):
    lcd.ellipse(120, 115, 32, 32, c)
    lcd.ellipse(120, 115, 31, 31, c)
    lcd.ellipse(120, 115, 30, 30, c)
    thick(120, 180, 120, 147, 16, c)
    r = (exit_ang - 90) * D2R
    sx, sy = 120 + 31 * math.cos(r), 115 + 31 * math.sin(r)
    ex, ey = 120 + 60 * math.cos(r), 115 + 60 * math.sin(r)
    thick(sx, sy, ex, ey, 16, c)
    head(ex, ey, exit_ang, c)


def fmt_dist(d):
    if d >= 1000:
        return "%.1f km" % (d / 1000)
    return "%d m" % (round(d / 10) * 10 if d >= 100 else d)


def draw(msg):
    lcd.fill(BLACK)
    lcd.ellipse(120, 120, 119, 119, GREY)
    m = msg.get("m", "straight")
    d = msg.get("d", 0)
    if m == "arrive":
        lcd.ellipse(120, 105, 40, 40, GREEN, True)
        lcd.text_big("OK", 120, 105, BLACK, scale=4, center=True)
    elif m == "uturn":
        uturn(ARROW)
    elif m == "roundabout":
        roundabout(msg.get("a", 0), ARROW)
    else:
        turn_arrow(ANGLES.get(m, 0), ARROW)
    col = GREEN if d < 50 else WHITE
    lcd.text_big(fmt_dist(d), 120, 32, col, scale=3, center=True)
    s = msg.get("s", "")
    if s:
        s = s[:20]
        lcd.text(s, 120 - len(s) * 4, 200, CYAN)
    lcd.show()


draw({"m": "straight", "d": 0, "s": "waiting for phone"})

if SOURCE == "uart":
    from machine import UART, Pin
    reader = LineReader(UART(0, UART_BAUD, tx=Pin(0), rx=Pin(1)))
else:
    reader = LineReader()

while True:
    for ln in reader.lines():
        try:
            draw(json.loads(ln))
        except (ValueError, AttributeError, TypeError):
            pass
