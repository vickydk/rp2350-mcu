# Motorcycle lean-angle gauge + JSON stream over USB.   tools/deploy.sh lean_angle
#
# The accelerometer alone reads "upright" in a steady corner, so lean comes
# from the gyro roll rate, corrected by:
#   - lean = atan(v * yaw_rate / g) when the phone sends GPS speed v (m/s),
#   - the accelerometer, but only while riding straight, when it doesn't.
#
# Keep the bike upright and still for ~1 s at start (calibration).
# FORWARD = the board axis pointing to the front of the bike. Lean right > 0.
#
# Out (20/s): {"t":12345,"lean":-23.4,"maxL":-41.0,"maxR":38.2,"v":12.5}
# In:         {"v": 15.2}  speed in m/s       {"reset": 1}  clear max values

import json
import math
import time

import displayio
import rp2350lcd
from linereader import LineReader
from ui import Text, poly, circle, thick_line, BLACK, WHITE, GREY, ORANGE, CYAN, YELLOW, DARK

FORWARD = (1, 0, 0)
TAU_GPS = 0.5
TAU_STRAIGHT = 2.0
STRAIGHT_YAW_DPS = 3.0
STRAIGHT_ROLL_DPS = 5.0
SPEED_TIMEOUT_S = 3.0
G = 9.80665
D2R = math.pi / 180


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(a):
    n = math.sqrt(dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n)


display = rp2350lcd.display(auto_refresh=False)
imu = rp2350lcd.imu()

# --- screen ---
root = displayio.Group()
root.append(circle(120, 120, 119, DARK))
for d in range(-60, 61, 10):
    r = (d - 90) * D2R
    r0 = 92 if d % 30 == 0 else 101
    root.append(poly(thick_line(120 + r0 * math.cos(r), 120 + r0 * math.sin(r),
                                120 + 113 * math.cos(r), 120 + 113 * math.sin(r), 3 if d % 30 == 0 else 2),
                     WHITE if d == 0 else GREY))
needle = poly(thick_line(120, 140, 120, 15, 8), ORANGE)
root.append(needle)
root.append(circle(120, 120, 9, WHITE))
big = Text(4, 120, 168, WHITE, scale=4)
maxes = Text(14, 120, 200, CYAN)
spd = Text(14, 120, 216, GREY)
for t in (big, maxes, spd):
    root.append(t)
msg = Text(10, 120, 120, YELLOW, scale=3)
hold = displayio.Group()
hold.append(msg)
display.root_group = hold
msg.text = "HOLD"
display.refresh()

# --- calibrate while still and upright ---
n = 300
sa = [0.0, 0.0, 0.0]
sg = [0.0, 0.0, 0.0]
for _ in range(n):
    a, g = imu.read()
    for i in range(3):
        sa[i] += a[i]
        sg[i] += g[i]
    time.sleep(0.003)
UP = unit(sa)
GBIAS = (sg[0] / n, sg[1] / n, sg[2] / n)
k = dot(FORWARD, UP)
FWD = unit((FORWARD[0] - k * UP[0], FORWARD[1] - k * UP[1], FORWARD[2] - k * UP[2]))
LEFT = cross(UP, FWD)


def to_bike(v):
    return (dot(v, FWD), dot(v, LEFT), dot(v, UP))


display.root_group = root

reader = LineReader()
speed = None
speed_t = 0.0
lean = 0.0
max_l = max_r = 0.0
last = time.monotonic_ns()
last_draw = 0.0

while True:
    now_s = time.monotonic()
    for line in reader.lines():
        try:
            m = json.loads(line)
            if "v" in m:
                speed, speed_t = float(m["v"]), now_s
            if m.get("reset"):
                max_l = max_r = 0.0
        except (ValueError, AttributeError, TypeError):
            pass
    v = speed if speed is not None and now_s - speed_t < SPEED_TIMEOUT_S else None

    a, g = imu.read()
    g = (g[0] - GBIAS[0], g[1] - GBIAS[1], g[2] - GBIAS[2])
    ab = to_bike(a)
    gx, gy, gz = to_bike(g)
    now = time.monotonic_ns()
    dt = (now - last) / 1e9
    last = now

    lr = lean * D2R
    yaw_rate = (gy * math.sin(lr) + gz * math.cos(lr)) * D2R
    lean += gx * dt
    ref = None
    if v is not None and v > 3:
        ref, tau = math.atan(v * -yaw_rate / G) / D2R, TAU_GPS
    elif abs(yaw_rate) < STRAIGHT_YAW_DPS * D2R and abs(gx) < STRAIGHT_ROLL_DPS:
        ref, tau = math.atan2(ab[1], ab[2]) / D2R, TAU_STRAIGHT
    if ref is not None:
        lean += dt / (tau + dt) * (ref - lean)
    max_l = min(max_l, lean)
    max_r = max(max_r, lean)

    if now_s - last_draw >= 0.05:
        last_draw = now_s
        r = (lean - 90) * D2R
        c, s = math.cos(r), math.sin(r)
        needle.points = [(int(x), int(y)) for x, y in
                         thick_line(120 - 20 * c, 120 - 20 * s, 120 + 105 * c, 120 + 105 * s, 8)]
        side = "R" if lean > 0.5 else ("L" if lean < -0.5 else "")
        big.text = "%d%s" % (abs(round(lean)), side)
        maxes.text = "L%3d    R%3d" % (abs(round(max_l)), round(max_r))
        spd.text = "GPS %3d km/h" % round(v * 3.6) if v is not None else "no speed"
        display.refresh()
        print(json.dumps({"t": int(now_s * 1000), "lean": round(lean, 1), "maxL": round(max_l, 1),
                          "maxR": round(max_r, 1), "v": v}))
