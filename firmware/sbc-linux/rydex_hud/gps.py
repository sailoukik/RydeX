"""Live position from any NMEA 0183 receiver (u-blox MAX-M10S by default).

NmeaParser turns bytes into fixes, GpsTracker turns fixes into a smooth position
for every screen frame, and GpsReceiver / GpsLog are where the bytes come from.
"""
import calendar
import math
import time
from typing import NamedTuple

from .geo import EARTH_R, distance_m
from .serial_port import SerialPort

KNOT_KMH = 1.852
MAX_LINE = 120            # NMEA allows 82; some receivers exceed it a little
LOST_AFTER_S = 3.0
PREDICT_S = 1.5           # never guess further ahead than this
MIN_COURSE_KMH = 4.0      # below this the reported direction is noise
MAX_HDOP = 8.0
MAX_JUMP_MPS = 90.0


class Fix(NamedTuple):
    lat: float
    lon: float
    speed_kmh: float
    course: "float | None"
    utc: float            # seconds since 1970, from the satellites
    hdop: "float | None" = None
    sats: "int | None" = None
    alt_m: "float | None" = None


def _checked(line):
    """Fields of a sentence with a valid checksum, else None."""
    if not line.startswith(b"$") or line[-3:-2] != b"*":
        return None
    total = 0
    for b in line[1:-3]:
        total ^= b
    try:
        if total != int(line[-2:], 16):
            return None
        return line[1:-3].decode("ascii").split(",")
    except ValueError:
        return None


def _degrees(value, side):
    """'1721.6960','N' -> 17.3616"""
    dot = value.index(".") if "." in value else len(value)
    deg = float(value[:dot - 2] or 0) + float(value[dot - 2:]) / 60.0
    return -deg if side in "SW" else deg


def _day_seconds(hhmmss):
    return int(hhmmss[:2]) * 3600 + int(hhmmss[2:4]) * 60 + float(hhmmss[4:])


class NmeaParser:
    """feed() returns one entry per RMC sentence: a Fix, or None when there is no fix."""

    def __init__(self):
        self._buf = b""
        self._quality = (None, None, None, None)  # time of day, hdop, sats, altitude
        self.errors = 0

    def feed(self, data):
        out = []
        *lines, self._buf = (self._buf + data).split(b"\n")
        if len(self._buf) > MAX_LINE:
            self._buf = self._buf[-MAX_LINE:]
        for line in lines:
            line = line.strip()
            line = line[max(0, line.rfind(b"$")):]  # drop noise glued on the front
            if not line.startswith(b"$"):
                continue
            f = _checked(line)
            if f is None:
                self.errors += 1
                continue
            try:
                if f[0][2:] == "GGA":
                    self._gga(f)
                elif f[0][2:] == "RMC":
                    out.append(self._rmc(f))
            except (ValueError, IndexError):
                self.errors += 1
        return out

    def _gga(self, f):
        def number(text, kind=float):
            return kind(text) if text else None
        self._quality = (_day_seconds(f[1]) if f[1] else None, number(f[8]), number(f[7], int),
                         number(f[9]))

    def _rmc(self, f):
        if f[2] != "A":
            return None
        lat, lon = _degrees(f[3], f[4]), _degrees(f[5], f[6])
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("position out of range")
        tod = _day_seconds(f[1])
        day = calendar.timegm((2000 + int(f[9][4:6]), int(f[9][2:4]), int(f[9][:2]), 0, 0, 0))
        at, hdop, sats, alt = self._quality
        if at is None or abs(at - tod) > 2:
            hdop = sats = alt = None  # GGA is from another moment
        speed = float(f[7] or 0) * KNOT_KMH
        return Fix(lat, lon, speed, float(f[8]) % 360 if f[8] else None, day + tod, hdop, sats, alt)


class Position(NamedTuple):
    lat: float
    lon: float
    heading: float
    speed_kmh: float


class GpsTracker:
    """Smooth position between fixes; coasts briefly, then reports the signal as lost."""

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self.fix = None
        self._at = -math.inf        # local time of self.fix
        self._heading = 0.0
        self._odd = 0
        self._shown = None
        self._shown_at = 0.0

    @property
    def live(self):
        return self._clock() - self._at < LOST_AFTER_S

    def utc(self):
        """Satellite time now, or None. The Radxa has no battery-backed clock."""
        return self.fix.utc + self._clock() - self._at if self.fix else None

    def update(self, fix):
        now = self._clock()
        if fix is None or (fix.hdop is not None and fix.hdop > MAX_HDOP):
            return
        if self.live:
            jump = distance_m(self.fix.lat, self.fix.lon, fix.lat, fix.lon)
            # One wild fix is a reflection; three in a row are the truth.
            if jump > 50 + MAX_JUMP_MPS * (now - self._at) and self._odd < 2:
                self._odd += 1
                return
        self._odd = 0
        self.fix, self._at = fix, now
        if fix.course is not None and fix.speed_kmh >= MIN_COURSE_KMH:
            self._heading = fix.course

    def position(self):
        """Best estimate for right now, or None before the first fix."""
        if self.fix is None:
            return None
        now, fix = self._clock(), self.fix
        lat, lon = fix.lat, fix.lon
        if fix.speed_kmh >= MIN_COURSE_KMH:
            ahead = fix.speed_kmh / 3.6 * min(now - self._at, PREDICT_S)
            a = math.radians(self._heading)
            lat += math.degrees(ahead * math.cos(a) / EARTH_R)
            lon += math.degrees(ahead * math.sin(a) / (EARTH_R * math.cos(math.radians(lat))))
        if self._shown and distance_m(*self._shown, lat, lon) < 100:
            # Glide to each new fix instead of stepping.
            k = 1 - math.exp(-6.0 * (now - self._shown_at))
            lat = self._shown[0] + (lat - self._shown[0]) * k
            lon = self._shown[1] + (lon - self._shown[1]) * k
        self._shown, self._shown_at = (lat, lon), now
        return Position(lat, lon, self._heading, fix.speed_kmh)


class GpsReceiver:
    """A real receiver on a serial port."""

    def __init__(self, path, baud):
        self._port = SerialPort(path, baud)
        self.parser = NmeaParser()

    def poll(self):
        return self.parser.feed(self._port.read())

    def close(self):
        self._port.close()


class GpsLog:
    """Plays a recorded NMEA file back at the pace it was recorded."""

    def __init__(self, path, clock=time.monotonic):
        self._clock, self._start = clock, None
        fixes = NmeaParser().feed(path.read_bytes() + b"\n")
        times = [f.utc for f in fixes if f]
        if not times:
            raise ValueError(f"{path} has no valid GPS positions")
        self._queue, last = [], times[0]
        for f in fixes:
            last = f.utc if f else last
            self._queue.append((last - times[0], f))
        self._queue.reverse()

    def poll(self):
        now = self._clock()
        if self._start is None:
            self._start = now
        out = []
        while self._queue and self._queue[-1][0] <= now - self._start:
            out.append(self._queue.pop()[1])
        return out

    def close(self):
        pass
