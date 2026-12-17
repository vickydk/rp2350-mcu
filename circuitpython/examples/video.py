# Play a .rvid clip in a loop. Make one with:
#   python3 tools/make_video.py clip.mp4 -o out/clip.rvid --size 120 --fps 15 --seconds 4
# copy out/clip.rvid to CIRCUITPY/clip.rvid, then:  tools/deploy.sh video
# File: b"RV", width u16, height u16, fps u8, 1 spare byte, then RGB565 big-endian frames.
import os
import struct
import time

import bitmaptools
import displayio
import rp2350lcd

PATH = "/clip.rvid"

display = rp2350lcd.display(auto_refresh=False)

with open(PATH, "rb") as f:
    magic, w, h, fps, _ = struct.unpack("<2sHHBB", f.read(8))
    if magic != b"RV":
        raise ValueError("not a .rvid file")
    frame_bytes = w * h * 2
    n_frames = (os.stat(PATH)[6] - 8) // frame_bytes
    bmp = displayio.Bitmap(w, h, 65536)
    shader = displayio.ColorConverter(input_colorspace=displayio.Colorspace.RGB565)
    root = displayio.Group()
    root.append(displayio.TileGrid(bmp, pixel_shader=shader, x=(240 - w) // 2, y=(240 - h) // 2))
    display.root_group = root
    display.refresh()

    period = 1 / fps
    frames = 0
    t_report = time.monotonic()
    while True:
        f.seek(8)
        t = time.monotonic()
        for _ in range(n_frames):
            bitmaptools.readinto(bmp, f, 16, element_size=2, swap_bytes_in_element=True)
            bmp.dirty()
            display.refresh()
            frames += 1
            t += period
            wait = t - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            else:
                t = time.monotonic()   # slower than the clip's fps: run flat out
        now = time.monotonic()
        print("%.1f fps (clip %d fps)" % (frames / (now - t_report), fps))
        frames, t_report = 0, now
