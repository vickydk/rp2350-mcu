#!/usr/bin/env python3
"""Pretend to be a phone with GPS: ride a route and stream positions to map_view.

    tools/deploy.sh map_view
    .venv/bin/python tools/send_route.py                 (finds /dev/cu.usbmodem*)
    .venv/bin/python tools/send_route.py --speed 15 --rate 5

The route is a small loop of streets (metres east/north of a start point near
Monas, Jakarta). Positions go out as {"lat","lon","hdg","v"} JSON lines, like a
phone app would send its GPS fix.
"""
import argparse
import glob
import json
import math
import time

import serial

START = (-6.1754, 106.8272)   # lat, lon
ROUTE_M = [(0, 0), (0, 300), (200, 300), (200, 500), (-100, 500), (-100, 150), (0, 0)]
R = 6371000.0


def to_latlon(e, n):
    lat0, lon0 = START
    lat = lat0 + math.degrees(n / R)
    lon = lon0 + math.degrees(e / (R * math.cos(math.radians(lat0))))
    return lat, lon


def bearing(a, b):
    return math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 360


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("port", nargs="?")
    p.add_argument("--speed", type=float, default=10.0, help="m/s (10 = 36 km/h)")
    p.add_argument("--rate", type=float, default=5.0, help="positions per second")
    a = p.parse_args()
    port = a.port or (glob.glob("/dev/cu.usbmodem*") or [None])[0]
    if not port:
        raise SystemExit("board not found: no /dev/cu.usbmodem* port")

    route_ll = [list(to_latlon(e, n)) for e, n in ROUTE_M]
    legs = list(zip(ROUTE_M, ROUTE_M[1:]))
    with serial.Serial(port, 115200, timeout=0) as s:
        s.write((json.dumps({"route": [[round(x, 7) for x in p_] for p_ in route_ll]}) + "\n").encode())
        time.sleep(0.3)
        while True:
            for a0, b0 in legs:
                length = math.dist(a0, b0)
                hdg = bearing(a0, b0)
                d = 0.0
                while d < length:
                    f = d / length
                    e = a0[0] + (b0[0] - a0[0]) * f
                    n = a0[1] + (b0[1] - a0[1]) * f
                    lat, lon = to_latlon(e, n)
                    msg = {"lat": round(lat, 7), "lon": round(lon, 7), "hdg": round(hdg, 1), "v": a.speed}
                    s.write((json.dumps(msg) + "\n").encode())
                    print(f"hdg {hdg:5.1f}  leg {length - d:5.0f} m left")
                    time.sleep(1 / a.rate)
                    d += a.speed / a.rate
            s.write((json.dumps({"route": [[round(x, 7) for x in p_] for p_ in route_ll]}) + "\n").encode())


if __name__ == "__main__":
    main()
