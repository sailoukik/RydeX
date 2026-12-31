"""ESP32-C3 supervisor telemetry: newline-delimited JSON over UART (115200 8N1).

Matches the line printed by firmware/supervisor-esp32c3/src/main.cpp at 4 Hz:
{"state":"RUNNING","ign_v":14.10,"bat_v":4.12,"bl_pct":85,"sbc_alive":1}
"""
import json
import math
import time
from typing import NamedTuple

from .serial_port import SerialPort

STATES = {"SLEEP_WAIT_IGN", "BOOTING_SBC", "RUNNING", "GRACE_STOP", "BATTERY_RUN",
          "SHUTTING_DOWN"}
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
    """Call poll() regularly; a damaged or missing link only makes `alive` false."""

    def __init__(self, path, baud=115200):
        self._port = SerialPort(path, baud)
        self._last_rx = -math.inf
        self.parser = LineParser()
        self.status = None

    @property
    def alive(self):
        return time.monotonic() - self._last_rx < STALE_AFTER_S

    def poll(self):
        """Read whatever arrived; returns the new status objects, oldest first."""
        out = self.parser.feed(self._port.read())
        if out:
            self.status, self._last_rx = out[-1], time.monotonic()
        return out

    def close(self):
        self._port.close()
