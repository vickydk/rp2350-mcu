# Minimal QMI8658 (6-axis accel + gyro) driver for MicroPython.
# Register values follow Waveshare's demo: accel +-8 g, gyro +-512 dps.

import struct
import time

_WHO_AM_I = 0x00
_CTRL1 = 0x02
_CTRL2 = 0x03
_CTRL3 = 0x04
_CTRL5 = 0x06
_CTRL7 = 0x08
_TEMP_L = 0x33
_AX_L = 0x35

_ACC_LSB_PER_G = 4096.0    # +-8 g
_GYR_LSB_PER_DPS = 64.0    # +-512 dps
G = 9.80665


class QMI8658:
    def __init__(self, i2c, addr=None):
        self.i2c = i2c
        if addr is None:
            found = i2c.scan()
            addr = 0x6B if 0x6B in found else 0x6A
        self.addr = addr
        who = self._read(_WHO_AM_I, 1)[0]
        if who != 0x05:
            raise OSError("QMI8658 not found (WHO_AM_I=0x%02X at 0x%02X)" % (who, addr))
        self._write(_CTRL1, 0x40)  # register auto-increment, little-endian
        self._write(_CTRL2, 0x23)  # accel +-8 g, ODR ~1 kHz
        self._write(_CTRL3, 0x53)  # gyro +-512 dps, ODR ~1 kHz
        self._write(_CTRL5, 0x11)  # low-pass filters on
        self._write(_CTRL7, 0x03)  # enable accel + gyro
        time.sleep_ms(30)
        self._buf = bytearray(12)

    def _write(self, reg, val):
        self.i2c.writeto_mem(self.addr, reg, bytes((val,)))

    def _read(self, reg, n):
        return self.i2c.readfrom_mem(self.addr, reg, n)

    def read(self):
        """Return (ax, ay, az) in g and (gx, gy, gz) in deg/s, board axes."""
        self.i2c.readfrom_mem_into(self.addr, _AX_L, self._buf)
        ax, ay, az, gx, gy, gz = struct.unpack("<hhhhhh", self._buf)
        a = _ACC_LSB_PER_G
        w = _GYR_LSB_PER_DPS
        return (ax / a, ay / a, az / a), (gx / w, gy / w, gz / w)

    def temperature(self):
        lo, hi = self._read(_TEMP_L, 2)
        return struct.unpack("<h", bytes((lo, hi)))[0] / 256.0
