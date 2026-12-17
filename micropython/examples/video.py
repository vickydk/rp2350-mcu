# Play a short clip made by tools/make_video.py, in a loop.
#   mpremote cp out/clip.rvid :clip.rvid
#   mpremote run examples/video.py
#
# File layout: b"RV", width (u16 LE), height (u16 LE), fps (u8), 1 spare
# byte, then raw RGB565 big-endian frames back to back.
import struct
import time
import board
from gc9a01 import BLACK

PATH = "/clip.rvid"

lcd = board.display()
lcd.fill(BLACK)
lcd.show()

with open(PATH, "rb") as f:
    magic, w, h, fps, _ = struct.unpack("<2sHHBB", f.read(8))
    if magic != b"RV":
        raise ValueError("not a .rvid file")
    frame = bytearray(w * h * 2)
    x, y = (240 - w) // 2, (240 - h) // 2
    period = 1_000_000 // fps
    while True:
        f.seek(8)
        t = time.ticks_us()
        while f.readinto(frame) == len(frame):
            lcd.blit_raw(x, y, w, h, frame)
            t = time.ticks_add(t, period)
            wait = time.ticks_diff(t, time.ticks_us())
            if wait > 0:
                time.sleep_us(wait)
            else:
                t = time.ticks_us()   # too slow for this fps: just go as fast as we can
