# Show every 240x240 .raw image in /images on the CIRCUITPY drive.
# Make them with:  python3 tools/img2rgb565.py photo.jpg -o out/
# then copy out/*.raw into CIRCUITPY/images/ and:  tools/deploy.sh slideshow
import os
import time

import bitmaptools
import displayio
import rp2350lcd

DELAY_S = 3
FOLDER = "/images"

display = rp2350lcd.display()
bmp = displayio.Bitmap(240, 240, 65536)
shader = displayio.ColorConverter(input_colorspace=displayio.Colorspace.RGB565)
root = displayio.Group()
root.append(displayio.TileGrid(bmp, pixel_shader=shader))
display.root_group = root

files = sorted(f for f in os.listdir(FOLDER) if f.endswith(".raw") and not f.startswith("."))
print("images:", files)
while True:
    for name in files:
        with open(FOLDER + "/" + name, "rb") as f:
            # files are big-endian RGB565; swap into the bitmap's native order
            bitmaptools.readinto(bmp, f, 16, element_size=2, swap_bytes_in_element=True)
        bmp.dirty()
        time.sleep(DELAY_S)
