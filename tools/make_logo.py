#!/usr/bin/env python3
"""Convert a PNG logo (with transparency) into a small palette file the board can draw.

    python3 tools/make_logo.py                          (STRAOUR wordmark -> circuitpython/assets/straour_logo.bin)
    python3 tools/make_logo.py some_logo.png --width 100 -o circuitpython/assets/other.bin

Needs ffmpeg. Output: b"LG", width u16, height u16, colours u8, palette (colours x RGB),
then width*height palette indices (index 0 = transparent).
Half-transparent edge pixels are blended onto a dark map colour, so the edges stay smooth
over the night-style Mapbox map.
"""
import argparse
import pathlib
import struct
import subprocess
from collections import Counter

DEFAULT_SRC = pathlib.Path.home() / "workspaces/src/github.com/vickydk/straour/assets/brand/straour_logo_wordmark.png"
BACKDROP = (32, 42, 54)        # roughly the navigation-night map colour
MAX_COLOURS = 15               # + 1 transparent


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("src", nargs="?", type=pathlib.Path, default=DEFAULT_SRC)
    p.add_argument("--width", type=int, default=104)
    p.add_argument("-o", "--out", type=pathlib.Path,
                   default=pathlib.Path(__file__).resolve().parent.parent / "circuitpython/assets/straour_logo.bin")
    a = p.parse_args()

    # find the scaled height first
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height",
                            "-of", "csv=p=0", str(a.src)], capture_output=True, text=True, check=True).stdout
    sw, sh = map(int, probe.strip().split(","))
    w = a.width
    h = round(sh * w / sw)
    rgba = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(a.src), "-vf", f"scale={w}:{h}:flags=area",
                           "-f", "rawvideo", "-pix_fmt", "rgba", "pipe:1"], capture_output=True, check=True).stdout

    pixels = []
    for i in range(w * h):
        r, g, b, al = rgba[4 * i: 4 * i + 4]
        if al < 40:
            pixels.append(None)
        else:
            f = al / 255
            pixels.append(tuple(round(c * f + bg * (1 - f)) for c, bg in zip((r, g, b), BACKDROP)))

    # simple palette: most common colours after rounding to 5 bits per channel
    def q(c):
        return tuple((v >> 3) << 3 for v in c)

    counts = Counter(q(c) for c in pixels if c)
    palette = [c for c, _ in counts.most_common(MAX_COLOURS)]

    def nearest(c):
        return 1 + min(range(len(palette)), key=lambda k: sum((x - y) ** 2 for x, y in zip(c, palette[k])))

    idx = bytes(0 if c is None else nearest(c) for c in pixels)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "wb") as f:
        f.write(b"LG" + struct.pack("<HHB", w, h, len(palette) + 1))
        f.write(bytes((0, 0, 0)))
        for c in palette:
            f.write(bytes(c))
        f.write(idx)
    print(f"{a.src.name} -> {a.out} ({w}x{h}, {len(palette)} colours + transparent, {a.out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
