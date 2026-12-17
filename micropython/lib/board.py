# Pin map and helpers for the Waveshare RP2350-LCD-1.28.
# Pin numbers come from the CircuitPython board definition
# (ports/raspberrypi/boards/waveshare_rp2350_lcd_1_28/pins.c).

from machine import Pin, SPI, I2C, ADC

# GC9A01A round LCD, 240x240, on SPI1
LCD_DC = 8
LCD_CS = 9
LCD_CLK = 10   # SPI1 SCK
LCD_DIN = 11   # SPI1 TX (MOSI)
LCD_RST = 12
LCD_BL = 25    # backlight (PWM-able)

# QMI8658 6-axis IMU on I2C1
IMU_SDA = 6
IMU_SCL = 7
IMU_INT1 = 23
IMU_INT2 = 24

# Battery voltage through a resistor divider into ADC3
BAT_ADC = 29
# 1:2 divider, confirmed on the board: the pin reads 2.10 V on USB power = 4.2 V.
BAT_DIVIDER = 2.0

# Free pins on the 1.27 mm header (no on-board function):
# GP0-GP5, GP13-GP22, GP26-GP28 (GP26-28 are ADC0-2).
# Good choices for add-ons: UART0 on GP0 (TX) / GP1 (RX) for a BLE or GPS module.


# 75 MHz is the RP2350's SPI maximum at the default 150 MHz clock.
# If the picture shows noise or wrong pixels, try 40_000_000.
def display(baudrate=75_000_000):
    from gc9a01 import GC9A01
    spi = SPI(1, baudrate=baudrate, polarity=0, phase=0,
              sck=Pin(LCD_CLK), mosi=Pin(LCD_DIN))
    return GC9A01(spi, dc=Pin(LCD_DC, Pin.OUT), cs=Pin(LCD_CS, Pin.OUT),
                  rst=Pin(LCD_RST, Pin.OUT), bl=LCD_BL)


def imu():
    from qmi8658 import QMI8658
    i2c = I2C(1, sda=Pin(IMU_SDA), scl=Pin(IMU_SCL), freq=400_000)
    return QMI8658(i2c)


_adc = None


def battery_volts():
    global _adc
    if _adc is None:
        _adc = ADC(Pin(BAT_ADC))
    return _adc.read_u16() * 3.3 / 65535 * BAT_DIVIDER
