# Motorcycle lean-angle gauge + JSON stream over USB.
#
# Why not just atan2(accel)? In a steady corner the bike leans so that
# gravity + centripetal force point straight down the bike's own axis, so
# the accelerometer reads "upright" at any lean. Lean must come from the
# gyro, corrected over time by a reference:
#   - with speed v (m/s) from the phone's GPS:  lean = atan(v * yaw_rate / g)
#   - without speed: the accelerometer, but only while the bike is going
#     straight (low yaw and roll rate); in corners it is gyro only.
#
# Mounting: keep the bike upright and still while this starts (it
# calibrates "up" and the gyro bias). Set FORWARD to the board axis that
# points to the front of the bike (sign matters). Lean right = positive.
#
# Output, ~20 lines/s:  {"t":12345,"lean":-23.4,"maxL":-41.0,"maxR":38.2,"v":12.5}
# Input (optional), one per line:  {"v": 15.2}   (speed in m/s)
# Also:  {"reset": 1}  clears the max values.

import array
import json
import math
import time

import board
from linereader import LineReader
from gc9a01 import color, BLACK, WHITE, GREY, ORANGE, CYAN, YELLOW

FORWARD = (1, 0, 0)        # board axis pointing forward; try (0,1,0), (0,-1,0)...
TAU_GPS = 0.5              # s, how fast the GPS reference pulls the gyro estimate
TAU_STRAIGHT = 2.0         # s, same for the accelerometer when riding straight
STRAIGHT_YAW_DPS = 3.0     # "straight" = yaw rate below this ...
STRAIGHT_ROLL_DPS = 5.0    # ... and roll rate below this
SPEED_TIMEOUT_MS = 3000    # forget speed if the phone stops sending
G = 9.80665
D2R = math.pi / 180


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(a):
    n = math.sqrt(dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n)


lcd = board.display()
imu = board.imu()

# --- calibrate while still and upright ---
lcd.fill(BLACK)
lcd.text_big("HOLD", 120, 105, YELLOW, scale=3, center=True)
lcd.text("calibrating...", 64, 140, WHITE)
lcd.show()
n = 300
sa = [0.0, 0.0, 0.0]
sg = [0.0, 0.0, 0.0]
for _ in range(n):
    a, g = imu.read()
    for i in range(3):
        sa[i] += a[i]
        sg[i] += g[i]
    time.sleep_ms(3)
UP = unit(sa)
GBIAS = (sg[0] / n, sg[1] / n, sg[2] / n)
f = FORWARD
k = dot(f, UP)
FWD = unit((f[0] - k * UP[0], f[1] - k * UP[1], f[2] - k * UP[2]))
LEFT = cross(UP, FWD)


def to_bike(v):
    return (dot(v, FWD), dot(v, LEFT), dot(v, UP))


# --- USB input (speed from the phone/PC) ---
reader = LineReader()
speed = None
speed_ms = 0


def read_input():
    global speed, speed_ms, max_l, max_r
    for line in reader.lines():
        try:
            msg = json.loads(line)
            if "v" in msg:
                speed = float(msg["v"])
                speed_ms = time.ticks_ms()
            if msg.get("reset"):
                max_l = max_r = 0.0
        except (ValueError, AttributeError, TypeError):
            pass


# --- drawing ---
def draw(lean, v):
    lcd.fill(BLACK)
    # scale: ticks every 10 deg from -60 to +60 on the upper arc
    for d in range(-60, 61, 10):
        r = (d - 90) * D2R
        r0 = 100 if d % 30 else 92
        lcd.line(int(120 + r0 * math.cos(r)), int(120 + r0 * math.sin(r)),
                 int(120 + 112 * math.cos(r)), int(120 + 112 * math.sin(r)), GREY)
    # needle = the bike, tilted by the lean angle
    r = (lean - 90) * D2R
    c, s = math.cos(r), math.sin(r)
    px, py = -s * 4, c * 4  # perpendicular offset for thickness
    tip = (120 + 105 * c, 120 + 105 * s)
    base = (120 - 20 * c, 120 - 20 * s)
    pts = array.array("h", [int(base[0] + px), int(base[1] + py), int(tip[0] + px), int(tip[1] + py),
                            int(tip[0] - px), int(tip[1] - py), int(base[0] - px), int(base[1] - py)])
    lcd.poly(0, 0, pts, ORANGE, True)
    lcd.ellipse(120, 120, 8, 8, WHITE, True)
    side = "R" if lean > 0.5 else ("L" if lean < -0.5 else "")
    lcd.text_big("%d%s" % (abs(round(lean)), side), 120, 160, WHITE, scale=4, center=True)
    lcd.text("L%3d   R%3d" % (abs(round(max_l)), round(max_r)), 76, 192, CYAN)
    lcd.text("GPS %3d km/h" % (v * 3.6) if v is not None else "no speed", 72, 208, GREY)
    lcd.show()


lean = 0.0
max_l = max_r = 0.0
last = time.ticks_us()
last_draw = 0
while True:
    read_input()
    now_ms = time.ticks_ms()
    v = speed if (speed is not None and time.ticks_diff(now_ms, speed_ms) < SPEED_TIMEOUT_MS) else None

    a, g = imu.read()
    g = (g[0] - GBIAS[0], g[1] - GBIAS[1], g[2] - GBIAS[2])
    ab = to_bike(a)
    gx, gy, gz = to_bike(g)
    now = time.ticks_us()
    dt = time.ticks_diff(now, last) / 1e6
    last = now

    lean_r = lean * D2R
    yaw_rate = (gy * math.sin(lean_r) + gz * math.cos(lean_r)) * D2R   # rad/s, world vertical
    lean += gx * dt                                  # gyro: fast and smooth, but drifts
    if v is not None and v > 3:
        ref, tau = math.atan(v * -yaw_rate / G) / D2R, TAU_GPS
    elif abs(yaw_rate) < STRAIGHT_YAW_DPS * D2R and abs(gx) < STRAIGHT_ROLL_DPS:
        ref, tau = math.atan2(ab[1], ab[2]) / D2R, TAU_STRAIGHT
    else:
        ref = None                                   # cornering without speed: gyro only
    if ref is not None:
        k = dt / (tau + dt)
        lean += k * (ref - lean)
    max_l = min(max_l, lean)
    max_r = max(max_r, lean)

    if time.ticks_diff(now_ms, last_draw) >= 50:
        last_draw = now_ms
        draw(lean, v)
        print(json.dumps({"t": now_ms, "lean": round(lean, 1), "maxL": round(max_l, 1),
                          "maxR": round(max_r, 1), "v": v}))
