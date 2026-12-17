# Non-blocking line input from the USB serial console or a busio.UART.
# A line ends at "\n" or "\r".
import sys

import supervisor


class LineReader:
    def __init__(self, uart=None):
        self.uart = uart
        self.buf = ""

    def _read(self):
        if self.uart is not None:
            n = self.uart.in_waiting
            return self.uart.read(n).decode("utf-8") if n else ""
        n = supervisor.runtime.serial_bytes_available
        return sys.stdin.read(n) if n else ""

    def lines(self):
        """Complete lines received since the last call."""
        out = []
        for ch in self._read():
            if ch in "\r\n":
                if self.buf:
                    out.append(self.buf)
                self.buf = ""
            else:
                self.buf += ch
        return out
