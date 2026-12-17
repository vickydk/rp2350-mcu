# Heading-up map: the route is drawn around you and rotates so the
# direction of travel always points up, like Google Maps navigation.
#
#   tools/deploy.sh map_view
#
# Two sources of movement:
#   GPS  - the phone (or tools/send_route.py on the Mac) sends JSON lines:
#            {"route": [[lat, lon], [lat, lon], ...]}     once, replaces the route
#            {"lat": -6.17, "lon": 106.82, "hdg": 90, "v": 10.0}   ~1-5 times a second
#          hdg = degrees clockwise from north, v = m/s.
#   GYRO - when no GPS has arrived for 3 s: you stay in place and turning the
#          board turns the map (gyroscope yaw), to feel it without a phone.
#
# Keep the board still for ~1 s at start (gyro calibration).

import json
import math
import time

import displayio
import rp2350lcd
from linereader import LineReader
from ui import Text, poly, circle, thick_line, BLACK, WHITE, GREY, CYAN, ORANGE, DARK

CX, CY = 120, 150          # where "you" are on screen (below centre: more road ahead)
ROUTE_W = 10               # road width in pixels
ROUTE_COLOR = 0x3C8CFF
MAX_POINTS = 40            # route points kept (pool of shapes)
GPS_TIMEOUT_S = 3.0
R_EARTH = 6371000.0
D2R = math.pi / 180

# Built-in demo route in metres (east, north) from its start, so GYRO mode has
# something to show. tools/send_route.py rides the same shape around Monas, Jakarta.
DEMO_M = [(0, 0), (0, 300), (200, 300), (200, 500), (-100, 500), (-100, 150), (0, 0)]

display = rp2350lcd.display(auto_refresh=False)
imu = rp2350lcd.imu()

# ---------- screen ----------
root = displayio.Group()
root.append(circle(120, 120, 119, DARK))
roads = displayio.Group()
root.append(roads)
segs = [poly([(0, -50), (1, -50), (0, -49)], ROUTE_COLOR) for _ in range(MAX_POINTS - 1)]
joints = [circle(-50, -50, ROUTE_W // 2, ROUTE_COLOR) for _ in range(MAX_POINTS)]
for s in segs:
    roads.append(s)
for j in joints:
    roads.append(j)
root.append(poly([(CX, CY - 14), (CX + 10, CY + 10), (CX, CY + 4), (CX - 10, CY + 10)], ORANGE))
north = Text(1, 120, 20, 0xFF5050, scale=2)
north.text = "N"
root.append(north)
hdg_txt = Text(8, 120, 34, WHITE, scale=2)
info = Text(18, 120, 212, CYAN)
src = Text(6, 120, 228, GREY)
for t in (hdg_txt, info, src):
    root.append(t)
display.root_group = root

# ---------- route in local metres ----------
route = list(DEMO_M)       # (east, north) metres from origin
origin = None              # (lat0, lon0, cos(lat0)) once a GPS route/position arrives


def to_m(lat, lon):
    global origin
    if origin is None:
        origin = (lat, lon, math.cos(lat * D2R))
    lat0, lon0, c = origin
    return ((lon - lon0) * D2R * R_EARTH * c, (lat - lat0) * D2R * R_EARTH)


# ---------- gyro calibration ----------
n = 150
sa = [0.0, 0.0, 0.0]
sg = [0.0, 0.0, 0.0]
for _ in range(n):
    a, g = imu.read()
    for i in range(3):
        sa[i] += a[i]
        sg[i] += g[i]
    time.sleep(0.004)
mag = math.sqrt(sum(v * v for v in sa))
UP = (sa[0] / mag, sa[1] / mag, sa[2] / mag)
GBIAS = (sg[0] / n, sg[1] / n, sg[2] / n)

# ---------- state ----------
reader = LineReader()
pos = (0.0, 0.0)           # metres
hdg = 0.0                  # shown heading, degrees
gps_hdg = 0.0              # last heading from GPS
speed = 0.0
last_fix = -100.0
mode = "GYRO"
DIRS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")


def clamp(v):
    return max(-800, min(1040, int(v)))


def redraw():
    h = hdg * D2R
    ch, sh = math.cos(h), math.sin(h)
    scale = max(1.2, min(4.0, speed * 0.25 + 1.2))      # zoom out a bit when faster (m per px)
    pts = []
    for (x, y) in route[:MAX_POINTS]:
        dx, dy = x - pos[0], y - pos[1]
        sx = dx * ch - dy * sh
        up = dx * sh + dy * ch
        pts.append((CX + sx / scale, CY - up / scale))
    for i, s in enumerate(segs):
        if i + 1 < len(pts):
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            s.points = [(clamp(px), clamp(py)) for px, py in thick_line(x0, y0, x1, y1, ROUTE_W)]
        else:
            s.points = [(0, -50), (1, -50), (0, -49)]
    for i, j in enumerate(joints):
        if i < len(pts):
            j.x, j.y = clamp(pts[i][0]), clamp(pts[i][1])
        else:
            j.x, j.y = -50, -50
    # north marker on the rim
    north.x = int(120 - sh * 100) - 6
    north.y = int(120 - ch * 100) - 12
    hd = round(hdg) % 360
    hdg_txt.text = "%03d %s" % (hd, DIRS[int((hd + 22.5) // 45) % 8])
    info.text = "%d km/h" % round(speed * 3.6) if mode == "GPS" else "turn the board"
    src.text = mode
    display.refresh()


def ang_diff(a, b):
    return (a - b + 180) % 360 - 180


last = time.monotonic()
last_draw = 0.0
frames = 0
last_report = last
while True:
    now = time.monotonic()
    dt = now - last
    last = now

    for line in reader.lines():
        try:
            m = json.loads(line)
            if "route" in m:
                origin = None
                route = [to_m(p[0], p[1]) for p in m["route"]][:MAX_POINTS]
            if "lat" in m and "lon" in m:
                pos = to_m(float(m["lat"]), float(m["lon"]))
                gps_hdg = float(m.get("hdg", gps_hdg))
                speed = float(m.get("v", 0))
                last_fix = now
        except (ValueError, AttributeError, TypeError, KeyError, IndexError):
            pass

    if now - last_fix < GPS_TIMEOUT_S:
        mode = "GPS"
        # glide toward the GPS heading and dead-reckon between fixes, so it moves smoothly
        hdg = (hdg + ang_diff(gps_hdg, hdg) * min(1.0, dt * 6)) % 360
        h = hdg * D2R
        pos = (pos[0] + speed * dt * math.sin(h), pos[1] + speed * dt * math.cos(h))
    else:
        mode = "GYRO"
        speed = 0.0
        _, g = imu.read()
        yaw = ((g[0] - GBIAS[0]) * UP[0] + (g[1] - GBIAS[1]) * UP[1] + (g[2] - GBIAS[2]) * UP[2])
        if abs(yaw) > 0.5:                                  # ignore tiny gyro noise
            hdg = (hdg - yaw * dt) % 360                    # turning left lowers the heading

    if now - last_draw >= 0.06:
        last_draw = now
        redraw()
        frames += 1
        if now - last_report >= 5:
            print("map: %s, %.1f fps, hdg %d" % (mode, frames / (now - last_report), hdg))
            frames, last_report = 0, now
