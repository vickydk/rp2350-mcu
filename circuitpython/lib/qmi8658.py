# QMI8658 6-axis IMU for CircuitPython: accel +-8 g, gyro +-512 dps.
import struct
import time

_ADDRS = (0x6B, 0x6A)


class QMI8658:
    def __init__(self, i2c):
        self.i2c = i2c
        while not i2c.try_lock():
            pass
        found = i2c.scan()
        self.addr = ([a for a in _ADDRS if a in found] or [None])[0]
        if self.addr is None or self._read(0x00, 1)[0] != 0x05:
            raise OSError("QMI8658 not found")
        for reg, val in ((0x02, 0x40),   # auto-increment, little-endian
                         (0x03, 0x23),   # accel +-8 g, ~1 kHz
                         (0x04, 0x53),   # gyro +-512 dps, ~1 kHz
                         (0x06, 0x11),   # low-pass filters
                         (0x08, 0x03)):  # enable accel + gyro
            i2c.writeto(self.addr, bytes((reg, val)))
        self._reg = bytes((0x35,))
        self._buf = bytearray(12)
        # The gyro returns zeros for a short while after power-up; wait until it
        # delivers real data so callers can calibrate straight away.
        t0 = time.monotonic()
        time.sleep(0.05)
        while time.monotonic() - t0 < 1.0:
            self.i2c.writeto_then_readfrom(self.addr, self._reg, self._buf)
            if any(self._buf[6:]):
                break
            time.sleep(0.01)
        time.sleep(0.1)

    def _read(self, reg, n):
        b = bytearray(n)
        self.i2c.writeto_then_readfrom(self.addr, bytes((reg,)), b)
        return b

    def read(self):
        """((ax, ay, az) in g, (gx, gy, gz) in deg/s), board axes."""
        self.i2c.writeto_then_readfrom(self.addr, self._reg, self._buf)
        ax, ay, az, gx, gy, gz = struct.unpack("<hhhhhh", self._buf)
        return (ax / 4096, ay / 4096, az / 4096), (gx / 64, gy / 64, gz / 64)

    def temperature(self):
        return struct.unpack("<h", self._read(0x33, 2))[0] / 256
