"""ESP32-C3 supervisor telemetry: newline-delimited JSON over UART (115200 8N1).

Matches the line printed by firmware/supervisor-esp32c3/src/main.cpp at 4 Hz:
{"state":"RUNNING","ign_v":14.10,"bat_v":4.12,"bl_pct":85,"sbc_alive":1}
"""
import errno
import json
import math
import os
import termios
import time
import tty
from typing import NamedTuple

STATES = {"SLEEP_WAIT_IGN", "BOOTING_SBC", "RUNNING", "GRACE_STOP", "SHUTTING_DOWN"}
MAX_LINE = 512
STALE_AFTER_S = 1.5  # six missed 4 Hz frames


class SupervisorStatus(NamedTuple):
    state: str
    ign_v: float
    bat_v: float
    bl_pct: int
    sbc_alive: bool


def parse_line(line):
    """One telemetry line -> SupervisorStatus, or None if it is damaged."""
    try:
        d = json.loads(line)
        st = SupervisorStatus(d["state"], float(d["ign_v"]), float(d["bat_v"]),
                              int(d["bl_pct"]), bool(d["sbc_alive"]))
    except (ValueError, KeyError, TypeError, OverflowError):
        return None
    ok = (st.state in STATES and math.isfinite(st.ign_v) and math.isfinite(st.bat_v)
          and 0 <= st.ign_v < 60 and 0 <= st.bat_v < 10 and 0 <= st.bl_pct <= 100)
    return st if ok else None


class LineParser:
    """Reassembles lines from arbitrary UART chunks and drops corrupt ones."""

    def __init__(self):
        self._buf = b""
        self._skip = False
        self.errors = 0

    def feed(self, data):
        out = []
        *lines, self._buf = (self._buf + data).split(b"\n")
        for line in lines:
            if self._skip:  # tail of an overlong line
                self._skip = False
                continue
            line = line.strip()
            if not line:
                continue
            st = parse_line(line)
            if st:
                out.append(st)
            else:
                self.errors += 1
        if len(self._buf) > MAX_LINE:
            self._buf = b""
            if not self._skip:
                self.errors += 1
            self._skip = True
        return out


class SupervisorLink:
    """Non-blocking serial reader. Call poll() regularly; it reconnects by itself."""

    def __init__(self, path, baud=115200):
        self.path = path
        self._speed = getattr(termios, f"B{baud}")
        self._fd = None
        self._retry_at = 0.0
        self._last_rx = -math.inf
        self.parser = LineParser()
        self.status = None

    @property
    def alive(self):
        return time.monotonic() - self._last_rx < STALE_AFTER_S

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
        self._fd, self.parser = fd, LineParser()

    def poll(self):
        """Read whatever arrived; returns the new status objects, oldest first."""
        now = time.monotonic()
        if self._fd is None:
            if now < self._retry_at:
                return []
            try:
                self._open()
            except (termios.error, OSError):
                self._retry_at = now + 2.0
                return []
        out = []
        try:
            while True:
                chunk = os.read(self._fd, 4096)
                if not chunk:  # raw mode never returns empty unless the port hung up
                    raise OSError(errno.EIO, "serial port hung up")
                out += self.parser.feed(chunk)
        except OSError as exc:
            if exc.errno not in (errno.EAGAIN, errno.EWOULDBLOCK):
                self.close()
                self._retry_at = now + 2.0
        if out:
            self.status, self._last_rx = out[-1], now
        return out

    def close(self):
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None
