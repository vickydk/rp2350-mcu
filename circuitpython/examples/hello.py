# Display + IMU + battery test.   tools/deploy.sh hello
import time

import displayio
import rp2350lcd
from ui import Text, circle, WHITE, CYAN, YELLOW, GREY, BLACK

display = rp2350lcd.display()
imu = rp2350lcd.imu()

root = displayio.Group()
root.append(circle(120, 120, 119, GREY))
root.append(circle(120, 120, 117, BLACK))
title = Text(6, 120, 60, CYAN, scale=4)
title.text = "RP2350"
acc = Text(24, 120, 110, WHITE)
gyr = Text(24, 120, 128, WHITE)
tmp = Text(24, 120, 152, WHITE)
bat = Text(24, 120, 170, YELLOW)
for t in (title, acc, gyr, tmp, bat):
    root.append(t)
display.root_group = root

while True:
    (ax, ay, az), (gx, gy, gz) = imu.read()
    acc.text = "acc  %5.2f %5.2f %5.2f" % (ax, ay, az)
    gyr.text = "gyro %5.0f %5.0f %5.0f" % (gx, gy, gz)
    tmp.text = "temp %4.1f C" % imu.temperature()
    bat.text = "batt %4.2f V" % rp2350lcd.battery_volts()
    time.sleep(0.1)
