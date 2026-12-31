"""Non-blocking serial port reader that reconnects by itself (stdlib only)."""
import errno
import os
import termios
import time
import tty

RETRY_S = 2.0


class SerialPort:
    def __init__(self, path, baud):
        self.path = path
        self._speed = getattr(termios, f"B{baud}")
        self._fd = None
        self._retry_at = 0.0

    def _open(self):
        fd = os.open(self.path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            tty.setraw(fd)
            attrs = termios.tcgetattr(fd)
            attrs[2] |= termios.CLOCAL | termios.CREAD
            attrs[4] = attrs[5] = self._speed
            termios.tcsetattr(fd, termios.TCSANOW, attrs)
        except (termios.error, OSError):
            os.close(fd)
            raise
        self._fd = fd

    def read(self):
        """Everything that has arrived, or b"" (also while unplugged)."""
        now = time.monotonic()
        if self._fd is None:
            if now < self._retry_at:
                return b""
            try:
                self._open()
            except (termios.error, OSError):
                self._retry_at = now + RETRY_S
                return b""
        out = b""
        try:
            while True:
                chunk = os.read(self._fd, 4096)
                if not chunk:  # raw mode never returns empty unless the port hung up
                    raise OSError(errno.EIO, "serial port hung up")
                out += chunk
        except OSError as exc:
            if exc.errno not in (errno.EAGAIN, errno.EWOULDBLOCK):
                self.close()
                self._retry_at = now + RETRY_S
        return out

    def close(self):
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None
