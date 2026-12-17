#!/usr/bin/env python3
"""Pretend to be the phone: send a demo route to examples/nav.py over USB.

    tools/deploy.sh nav
    .venv/bin/python tools/send_nav.py            (finds /dev/cu.usbmodem*)
"""
import glob
import json
import sys
import time

import serial

ROUTE = [
    {"m": "straight", "d": 1200, "s": "Jl. Sudirman"},
    {"m": "straight", "d": 600, "s": "Jl. Sudirman"},
    {"m": "right", "d": 250, "s": "Jl. Thamrin"},
    {"m": "right", "d": 40, "s": "Jl. Thamrin"},
    {"m": "slight_left", "d": 800, "s": "Jl. Gatot Subroto"},
    {"m": "roundabout", "a": 90, "d": 300, "s": "Exit 2"},
    {"m": "sharp_left", "d": 120, "s": "Jl. Kebon Sirih"},
    {"m": "uturn", "d": 80, "s": "U-turn"},
    {"m": "arrive", "d": 0, "s": "Destination"},
]


def main() -> None:
    ports = sys.argv[1:] or glob.glob("/dev/cu.usbmodem*")
    if not ports:
        raise SystemExit("board not found: no /dev/cu.usbmodem* port")
    port = ports[0]
    with serial.Serial(port, 115200, timeout=1) as s:
        while True:
            for step in ROUTE:
                s.write((json.dumps(step) + "\n").encode())
                print("sent", step)
                time.sleep(2)


if __name__ == "__main__":
    main()
