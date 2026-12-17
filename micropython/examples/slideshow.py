# Show every 240x240 .raw image in /images, one after another.
# Make the .raw files on your PC with tools/img2rgb565.py, then:
#   mpremote mkdir :images
#   mpremote cp out/*.raw :images/
import os
import time
import board

DELAY_S = 3
lcd = board.display()

files = sorted(f for f in os.listdir("/images") if f.endswith(".raw"))
while True:
    for name in files:
        lcd.load_raw("/images/" + name)
        lcd.show()
        time.sleep(DELAY_S)
