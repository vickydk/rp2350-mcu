#!/usr/bin/env python3
"""Convert images to 240x240 raw RGB565 big-endian files for the board.

Needs ffmpeg (brew install ffmpeg). Images are scaled to cover the
square and centre-cropped; the round screen then hides the corners.

    python3 tools/img2rgb565.py photo1.jpg logo.png -o out/
"""
import argparse
import pathlib
import subprocess

SIZE = 240


def convert(src: pathlib.Path, dst: pathlib.Path, size: int) -> None:
    vf = f"scale={size}:{size}:force_original_aspect_ratio=increase,crop={size}:{size}"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-vf", vf,
         "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb565be", str(dst)],
        check=True,
    )
    expected = size * size * 2
    got = dst.stat().st_size
    if got != expected:
        raise SystemExit(f"{dst}: {got} bytes, expected {expected}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("images", nargs="+", type=pathlib.Path)
    p.add_argument("-o", "--out", type=pathlib.Path, default=pathlib.Path("out"))
    p.add_argument("--size", type=int, default=SIZE)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for src in a.images:
        dst = a.out / (src.stem + ".raw")
        convert(src, dst, a.size)
        print(f"{src} -> {dst} ({dst.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
