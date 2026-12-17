# Non-blocking line reader for USB serial (sys.stdin) or a machine.UART.
# A line ends at "\n" or "\r", so it works with scripts and with a
# terminal (mpremote sends "\r" when you press Enter).

import select
import sys


class LineReader:
    def __init__(self, uart=None):
        self.uart = uart
        self.buf = ""
        if uart is None:
            self.poll = select.poll()
            self.poll.register(sys.stdin, select.POLLIN)

    def _chars(self):
        if self.uart is not None:
            if self.uart.any():
                yield from self.uart.read().decode("utf-8", "ignore")
            return
        while self.poll.poll(0):
            yield sys.stdin.read(1)

    def lines(self):
        """Return the list of complete lines received since the last call."""
        out = []
        for ch in self._chars():
            if ch in "\r\n":
                if self.buf:
                    out.append(self.buf)
                self.buf = ""
            else:
                self.buf += ch
        return out
