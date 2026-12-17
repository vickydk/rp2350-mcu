#!/usr/bin/env python3
"""Mapbox maps on the RP2350 round display.

The board has no internet, so this script downloads map images from the
Mapbox Static Images API and sends them to the board over USB.

    tools/deploy.sh mapbox_live                    (board: viewer)
    .venv/bin/python tools/mapbox_map.py test      (test pattern, no token, checks the USB link)
    .venv/bin/python tools/mapbox_map.py live      (simulated ride around BSD, heading-up Mapbox map)
    .venv/bin/python tools/mapbox_map.py live --area monas
    .venv/bin/python tools/mapbox_map.py snapshot --lat -6.1754 --lon 106.8272 -o out/monas.raw
                                                   (one image for examples/slideshow.py)

Token: MAPBOX_ACCESS_TOKEN from the environment, else from a .env file in the
repo root (MAPBOX_ACCESS_TOKEN=pk....), else from `launchctl getenv`. It is never
printed. It needs the styles:tiles scope (Mapbox default public scopes have it).

Each map image is one Static Images API request: `live` asks for one per
--interval seconds and stops after --max-images, to stay inside the free tier.
"""
import argparse
import glob
import json
import math
import os
import pathlib
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request

import serial

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import send_route  # noqa: E402  (same simulated loop as map_view)

ROOT = pathlib.Path(__file__).resolve().parent.parent
SIZE = 240
MARKER_Y = 150            # where the board draws "you" (mapbox_live.py CY)


def token() -> str:
    t = os.environ.get("MAPBOX_ACCESS_TOKEN", "").strip()
    if not t and (ROOT / ".env").exists():
        for line in (ROOT / ".env").read_text().splitlines():
            if line.strip().startswith("MAPBOX_ACCESS_TOKEN="):
                t = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not t:
        try:
            t = subprocess.run(["launchctl", "getenv", "MAPBOX_ACCESS_TOKEN"],
                               capture_output=True, text=True).stdout.strip()
        except OSError:
            t = ""
    if not t:
        raise SystemExit("No Mapbox token found. Put MAPBOX_ACCESS_TOKEN=pk.... in "
                         f"{ROOT / '.env'} (it is git-ignored), or export it in this terminal.")
    return t


def metres_per_pixel(lat: float, zoom: float) -> float:
    return 78271.517 * math.cos(math.radians(lat)) / (2 ** zoom)


def fetch_png(lat, lon, zoom, bearing, style, tok) -> bytes:
    url = (f"https://api.mapbox.com/styles/v1/mapbox/{style}/static/"
           f"{lon:.6f},{lat:.6f},{zoom:.2f},{bearing:.1f}/{SIZE}x{SIZE}?access_token={tok}")
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        hint = {401: "token missing or invalid", 403: "token lacks the styles:tiles scope or URL is restricted",
                429: "rate limit hit, slow down"}.get(e.code, "")
        raise SystemExit(f"Mapbox answered HTTP {e.code} {hint}") from None


def to_rgb565(png: bytes, big_endian=False) -> bytes:
    fmt = "rgb565be" if big_endian else "rgb565le"
    out = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "pipe:0", "-vf", f"scale={SIZE}:{SIZE}",
                          "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", fmt, "pipe:1"],
                         input=png, capture_output=True, check=True).stdout
    if len(out) != SIZE * SIZE * 2:
        raise SystemExit("image conversion failed")
    return out


def data_port(arg):
    if arg:
        return arg
    ports = sorted(glob.glob("/dev/cu.usbmodem*"))
    if len(ports) < 2:
        raise SystemExit("Board data port not found. Deploy mapbox_live (it installs boot.py) and press RESET.")
    return ports[-1]


# Turn instruction codes shared with circuitpython/examples/mapbox_live.py
MANEUVERS = {"straight": 0, "slight left": 1, "left": 2, "sharp left": 3,
             "slight right": 4, "right": 5, "sharp right": 6, "uturn": 7}
ROUNDABOUT, NONE = 8, 255
NAMES = {v: k for k, v in MANEUVERS.items()}
NAMES[ROUNDABOUT] = "roundabout"


def send(port, rgb565_le: bytes, hdg: float, man: int = NONE, dist: float = 0) -> None:
    """Frame: b"MC", w, h, heading, maneuver code, metres to it, then pixels."""
    port.reset_input_buffer()
    port.write(b"MC" + struct.pack("<HHHBH", SIZE, SIZE, int(round(hdg)) % 360, man,
                                   min(65535, int(round(dist)))) + rgb565_le)
    if port.read(1) != b"K":
        print("  (no ack from board: is mapbox_live running?)")


def cmd_test(a):
    with serial.Serial(data_port(a.port), 115200, timeout=3) as p:
        t0 = time.time()
        for i in range(a.frames):
            hdg = (i * 15) % 360
            png = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                                  f"testsrc=size={SIZE}x{SIZE}:rate=1", "-vf", f"rotate={-math.radians(hdg)}",
                                  "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "pipe:1"],
                                 capture_output=True, check=True).stdout
            code = i % 9                      # cycle through every turn icon
            send(p, to_rgb565(png), hdg, code, 520 - 60 * code)
            print(f"frame {i + 1}: {NAMES.get(code, '?')} {520 - 60 * code} m")
            time.sleep(a.pause)
        dt = time.time() - t0
        print(f"sent {a.frames} frames in {dt:.1f} s = {a.frames / dt:.1f} frames/s (incl. image generation)")


def cmd_snapshot(a):
    png = fetch_png(a.lat, a.lon, a.zoom, a.bearing, a.style, token())
    pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.out).write_bytes(to_rgb565(png, big_endian=True))
    print(f"saved {a.out}: copy it to CIRCUITPY/images/ and run tools/deploy.sh slideshow")


# Loops of waypoints (lat, lon); Mapbox Directions snaps them to real streets.
AREAS = {
    # BSD City, Tangerang Selatan: The Breeze -> AEON Mall -> ICE BSD -> QBig -> Ocean Park -> The Breeze
    # (landmark positions from the Mapbox Search Box API)
    "bsd": [(-6.30132, 106.65328), (-6.30380, 106.64447), (-6.30325, 106.63627),
            (-6.28598, 106.63834), (-6.29258, 106.66928), (-6.30132, 106.65328)],
    # around Monas, Jakarta
    "monas": [(-6.1702, 106.8240), (-6.1702, 106.8300), (-6.1790, 106.8316),
              (-6.1812, 106.8250), (-6.1720, 106.8224), (-6.1702, 106.8240)],
}
ORIGIN = list(send_route.START)   # local metres are measured from here


def to_metres(lat, lon):
    lat0, lon0 = ORIGIN
    return (math.radians(lon - lon0) * send_route.R * math.cos(math.radians(lat0)),
            math.radians(lat - lat0) * send_route.R)


def to_latlon(e, n):
    lat0, lon0 = ORIGIN
    return (lat0 + math.degrees(n / send_route.R),
            lon0 + math.degrees(e / (send_route.R * math.cos(math.radians(lat0)))))


def directions_route(tok, area):
    """Real streets and turns from the Mapbox Directions API.

    Returns (points, cumulative metres, turns) where points are (east, north) metres
    and turns are (metres along the route, maneuver code)."""
    ORIGIN[:] = AREAS[area][0]
    way = AREAS[area]
    coords = ";".join(f"{lon},{lat}" for lat, lon in way)
    # waypoints=0;last: the middle points are "via" points, so no "arrive" halfway
    url = (f"https://api.mapbox.com/directions/v5/mapbox/driving/{coords}"
           f"?geometries=geojson&overview=full&steps=true&waypoints=0;{len(way) - 1}&access_token={tok}")
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            route = json.load(r)["routes"][0]
    except (urllib.error.HTTPError, KeyError, IndexError) as e:
        raise SystemExit(f"Mapbox Directions failed: {getattr(e, 'code', e)}") from None
    raw = [to_metres(lat, lon) for lon, lat in route["geometry"]["coordinates"]]
    pts = [p for i, p in enumerate(raw) if i == 0 or math.dist(p, raw[i - 1]) > 1]
    cum = [0.0]
    for p0, p1 in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.dist(p0, p1))

    turns = []
    for leg in route["legs"]:
        for st in leg["steps"]:
            mn = st["maneuver"]
            kind, mod = mn["type"], mn.get("modifier", "straight")
            if kind in ("depart", "arrive"):
                continue                       # the demo loops, so no start/finish
            if kind in ("roundabout", "rotary", "roundabout turn", "exit roundabout"):
                code = ROUNDABOUT
            elif mod in MANEUVERS and mod != "straight":
                code = MANEUVERS[mod]
            else:
                continue                       # "new name", "continue straight": not a turn
            lon, lat = mn["location"]
            m = to_metres(lat, lon)
            i = min(range(len(pts)), key=lambda k: math.dist(pts[k], m))
            turns.append((cum[i], code))
    turns.sort()
    return pts, cum, turns


def position_at(pts, cum, s):
    """(east, north, heading) at s metres along the route."""
    lo, hi = 0, len(cum) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if cum[mid] <= s:
            lo = mid
        else:
            hi = mid
    p0, p1 = pts[lo], pts[lo + 1]
    seg = cum[lo + 1] - cum[lo] or 1
    f = (s - cum[lo]) / seg
    return (p0[0] + (p1[0] - p0[0]) * f, p0[1] + (p1[1] - p0[1]) * f, send_route.bearing(p0, p1))


def next_turn(turns, total, s, show_within):
    """Instruction for a rider s metres along a looping route: (code, metres)."""
    if not turns:
        return MANEUVERS["straight"], 0
    ahead = [(d - s, c) for d, c in turns if d - s > 3]
    dist, code = ahead[0] if ahead else (turns[0][0] + total - s, turns[0][1])   # wrap into next lap
    if dist > show_within:
        return MANEUVERS["straight"], dist   # "go straight for ... m"
    return code, dist


def cmd_live(a):
    tok = token()
    if a.fake_route:
        pts = send_route.ROUTE_M
        cum = [0.0]
        for p0, p1 in zip(pts, pts[1:]):
            cum.append(cum[-1] + math.dist(p0, p1))
        turns = []
        where = "made-up loop near Monas, no turn data"
    else:
        pts, cum, turns = directions_route(tok, a.area)
        where = f"{a.area.upper()} via Mapbox Directions, 1 request, {len(turns)} turns"
    total = cum[-1]
    print(f"route: {total / 1000:.1f} km loop ({where}); riding lap after lap")
    sent = 0
    s = a.start_km * 1000
    with serial.Serial(data_port(a.port), 115200, timeout=3) as p:
        while sent < a.max_images:
            t_start = time.time()
            lap = int(s // total) + 1
            e, n, hdg = position_at(pts, cum, s % total)
            code, dist = next_turn(turns, total, s % total, a.show_turn_within)
            lat, lon = to_latlon(e, n)
            # put "you" at the board's marker (below centre): shift the map centre ahead
            ahead = (MARKER_Y - SIZE / 2) * metres_per_pixel(lat, a.zoom)
            h = math.radians(hdg)
            clat, clon = to_latlon(e + ahead * math.sin(h), n + ahead * math.cos(h))
            png = fetch_png(clat, clon, a.zoom, hdg, a.style, tok)
            send(p, to_rgb565(png), hdg, code, dist)
            sent += 1
            say = f"straight {dist:4.0f} m" if code == 0 else f"{NAMES[code]} in {dist:4.0f} m"
            print(f"image {sent}/{a.max_images}  lap {lap}  {s % total / 1000:5.2f} km  hdg {hdg:5.1f}  {say}")
            s += a.speed * a.interval
            time.sleep(max(0.0, a.interval - (time.time() - t_start)))
    print(f"done: {sent} Mapbox image requests used")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", help="board data port (default: the second /dev/cu.usbmodem*)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("test")
    t.add_argument("--frames", type=int, default=18)
    t.add_argument("--pause", type=float, default=0.0, help="seconds to hold each frame")
    s = sub.add_parser("snapshot")
    s.add_argument("--lat", type=float, required=True)
    s.add_argument("--lon", type=float, required=True)
    s.add_argument("--zoom", type=float, default=15.5)
    s.add_argument("--bearing", type=float, default=0)
    s.add_argument("--style", default="streets-v12")
    s.add_argument("-o", "--out", default="out/map.raw")
    lv = sub.add_parser("live")
    lv.add_argument("--zoom", type=float, default=16)
    lv.add_argument("--style", default="navigation-night-v1",
                    help="e.g. navigation-night-v1, navigation-day-v1, streets-v12, dark-v11")
    lv.add_argument("--speed", type=float, default=10.0, help="simulated speed, m/s")
    lv.add_argument("--interval", type=float, default=1.0, help="seconds between map images")
    lv.add_argument("--max-images", type=int, default=120, help="stop after this many API requests")
    lv.add_argument("--area", choices=sorted(AREAS), default="bsd", help="where to ride (default: bsd)")
    lv.add_argument("--start-km", type=float, default=0.0, help="start this far into the loop")
    lv.add_argument("--show-turn-within", type=float, default=300.0,
                    help="metres before a turn when its arrow replaces 'straight'")
    lv.add_argument("--fake-route", action="store_true", help="use the made-up loop instead of real streets")
    a = ap.parse_args()
    {"test": cmd_test, "snapshot": cmd_snapshot, "live": cmd_live}[a.cmd](a)


if __name__ == "__main__":
    main()
