#!/usr/bin/env python3
"""Turn a video clip into a .rvid file that examples/video.py plays.

Needs ffmpeg. The CIRCUITPY drive has 3 MB and no SD card, and
raw frames are big (240x240 = 112 KB each), so keep clips small:

    size  fps  seconds that fit in ~2.5 MB   (measured: 240x240 plays at most ~16 fps)
    240   10   ~2
    160   12   ~4
    120   15   ~6

    python3 tools/make_video.py clip.mp4 -o out/clip.rvid --size 120 --fps 15 --seconds 5
"""
import argparse
import pathlib
import struct
import subprocess

BUDGET = int(2.5 * 1024 * 1024)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("video", type=pathlib.Path)
    p.add_argument("-o", "--out", type=pathlib.Path, default=pathlib.Path("out/clip.rvid"))
    p.add_argument("--size", type=int, default=120, help="square frame size in pixels (max 240)")
    p.add_argument("--fps", type=int, default=15)
    p.add_argument("--start", type=float, default=0.0, help="start time in seconds")
    p.add_argument("--seconds", type=float, default=4.0)
    a = p.parse_args()

    s = a.size
    vf = f"fps={a.fps},scale={s}:{s}:force_original_aspect_ratio=increase,crop={s}:{s}"
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-ss", str(a.start), "-t", str(a.seconds),
         "-i", str(a.video), "-vf", vf, "-an", "-f", "rawvideo", "-pix_fmt", "rgb565be", "-"],
        check=True, capture_output=True,
    ).stdout
    frame = s * s * 2
    frames = len(raw) // frame
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "wb") as f:
        f.write(struct.pack("<2sHHBB", b"RV", s, s, a.fps, 0))
        f.write(raw[: frames * frame])
    size = a.out.stat().st_size
    print(f"{a.out}: {frames} frames, {s}x{s} @ {a.fps} fps, {size / 1024:.0f} KB")
    if size > BUDGET:
        print("warning: probably too big for the board's flash; lower --size, --fps or --seconds")


if __name__ == "__main__":
    main()
