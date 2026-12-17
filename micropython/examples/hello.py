# First test: display, IMU and battery. Run with:  mpremote run examples/hello.py
import time
import board
from gc9a01 import color, BLACK, WHITE, CYAN, YELLOW, GREY

lcd = board.display()
imu = board.imu()

while True:
    (ax, ay, az), (gx, gy, gz) = imu.read()
    lcd.fill(BLACK)
    lcd.ellipse(120, 120, 118, 118, GREY)
    lcd.text_big("RP2350", 120, 50, CYAN, scale=3, center=True)
    lcd.text("acc  %5.2f %5.2f %5.2f" % (ax, ay, az), 24, 100, WHITE)
    lcd.text("gyro %5.0f %5.0f %5.0f" % (gx, gy, gz), 24, 116, WHITE)
    lcd.text("temp %4.1f C" % imu.temperature(), 64, 140, WHITE)
    lcd.text("batt %4.2f V" % board.battery_volts(), 64, 156, YELLOW)
    lcd.show()
    time.sleep_ms(100)
