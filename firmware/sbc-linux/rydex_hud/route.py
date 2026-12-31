"""Routes and along-route guidance, for both GPX files and planned routes.

Guidance itself needs no routing engine (see router.py for planning). For GPX,
turn instructions come from <rtept> entries that carry a <type> (left, slight
right, roundabout, arrive, ...). A plain track without them still gives distance
remaining and off-route detection.
"""
import math
import xml.etree.ElementTree as ET
from bisect import bisect_right
from typing import NamedTuple

from .geo import EARTH_R, bearing_deg, distance_m

OFF_ROUTE_M = 60.0
_SEARCH_BACK_M = 200.0
_SEARCH_AHEAD_M = 1500.0


class Maneuver(NamedTuple):
    dist: float   # metres from route start
    turn: str     # "left", "slight right", "roundabout", "arrive", ...
    text: str


class Progress(NamedTuple):
    dist: float       # metres along route
    offset: float     # metres away from route
    remaining: float
    next: "Maneuver | None"
    to_next: float

    @property
    def off_route(self):
        return self.offset > OFF_ROUTE_M


class Route:
    def __init__(self, points, turns=(), pins=(), name="", seconds=None):
        """points: [(lat, lon)], turns: [(lat, lon, type, text)], pins: [(lat, lon, name)]

        seconds: expected riding time, if the planner gave one.
        """
        clean = []
        for pt in points:
            if not clean or pt != clean[-1]:
                clean.append(pt)
        if len(clean) < 2:
            raise ValueError("route needs at least two distinct points")
        self.points, self.pins, self.name, self.seconds = clean, list(pins), name, seconds
        self.cum = [0.0]
        for a, b in zip(clean, clean[1:]):
            self.cum.append(self.cum[-1] + distance_m(*a, *b))
        self.length = self.cum[-1]
        self.maneuvers = []
        at = 0.0
        for lat, lon, turn, text in turns:
            # Turns are in riding order, so only search forward from the last one.
            at, _ = self._project(lat, lon, at, self.length)
            self.maneuvers.append(Maneuver(at, turn, text))

    @classmethod
    def load(cls, path):
        root = ET.parse(path).getroot()
        for el in root.iter():
            el.tag = el.tag.rsplit("}", 1)[-1]  # accept GPX 1.0, 1.1 and no namespace

        def pos(el):
            lat, lon = float(el.get("lat")), float(el.get("lon"))
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError(f"bad coordinate {lat},{lon} in {path}")
            return lat, lon

        def text(el, tag):
            return (el.findtext(tag) or "").strip()

        rtepts = list(root.iter("rtept"))
        points = [pos(e) for e in root.iter("trkpt")] or [pos(e) for e in rtepts]
        turns = [(*pos(e), text(e, "type").lower(), text(e, "name"))
                 for e in rtepts if text(e, "type")]
        pins = [(*pos(e), text(e, "name")) for e in root.iter("wpt")]
        name = next((text(e, "name") for tag in ("trk", "rte", "metadata")
                     for e in root.iter(tag) if text(e, "name")), "")
        return cls(points, turns, pins, name)

    def _project(self, lat, lon, lo, hi):
        """Closest point on the route between distances lo..hi -> (dist, offset)."""
        i0 = max(0, bisect_right(self.cum, lo) - 1)
        kx = math.radians(1) * EARTH_R * math.cos(math.radians(lat))
        ky = math.radians(1) * EARTH_R
        best_d, best_off = lo, math.inf
        for i in range(i0, len(self.points) - 1):
            if self.cum[i] > hi:
                break
            (alat, alon), (blat, blon) = self.points[i], self.points[i + 1]
            ax, ay = (alon - lon) * kx, (alat - lat) * ky
            dx, dy = (blon - alon) * kx, (blat - alat) * ky
            seg = self.cum[i + 1] - self.cum[i]
            t = max(0.0, min(1.0, -(ax * dx + ay * dy) / ((dx * dx + dy * dy) or 1.0)))
            along = max(lo, min(hi, self.cum[i] + t * seg))
            t = (along - self.cum[i]) / seg if seg else 0.0
            off = math.hypot(ax + t * dx, ay + t * dy)
            if off < best_off:
                best_d, best_off = along, off
        return best_d, best_off

    def progress(self, lat, lon, last=None):
        """Locate the rider. `last` (previous distance) keeps overlapping legs apart."""
        dist = off = None
        if last is not None:
            dist, off = self._project(lat, lon, max(0.0, last - _SEARCH_BACK_M),
                                      min(self.length, last + _SEARCH_AHEAD_M))
        if off is None or off > OFF_ROUTE_M:
            dist, off = self._project(lat, lon, 0.0, self.length)
        nxt = next((m for m in self.maneuvers if m.dist > dist + 5.0), None)
        return Progress(dist, off, self.length - dist, nxt,
                        (nxt.dist if nxt else self.length) - dist)

    def at(self, dist):
        """Position and bearing at a distance along the route -> (lat, lon, bearing)."""
        dist = max(0.0, min(self.length, dist))
        i = min(bisect_right(self.cum, dist) - 1, len(self.points) - 2)
        a, b = self.points[i], self.points[i + 1]
        t = (dist - self.cum[i]) / ((self.cum[i + 1] - self.cum[i]) or 1.0)
        return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, bearing_deg(*a, *b)
