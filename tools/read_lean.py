#!/usr/bin/env python3
"""Read the lean-angle stream from examples/lean_angle.py and save it as CSV.

    tools/deploy.sh lean_angle
    .venv/bin/python tools/read_lean.py /dev/cu.usbmodem* ride.csv [--speed 12.5]

--speed sends a fixed speed (m/s) once a second, to try the GPS-corrected
mode at a desk. In the real setup the phone app sends its GPS speed.
"""
import argparse
import csv
import json
import time

import serial


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("port")
    p.add_argument("csv", nargs="?", default="lean.csv")
    p.add_argument("--speed", type=float)
    a = p.parse_args()
    last_sent = 0.0
    with serial.Serial(a.port, 115200, timeout=1) as s, open(a.csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_ms", "lean_deg", "max_left", "max_right", "speed_ms"])
        while True:
            if a.speed is not None and time.time() - last_sent > 1:
                s.write((json.dumps({"v": a.speed}) + "\n").encode())
                last_sent = time.time()
            line = s.readline().decode(errors="ignore").strip()
            if not line.startswith("{"):
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            w.writerow([d["t"], d["lean"], d["maxL"], d["maxR"], d["v"]])
            f.flush()
            print(f"lean {d['lean']:6.1f}  maxL {d['maxL']:6.1f}  maxR {d['maxR']:6.1f}")


if __name__ == "__main__":
    main()
