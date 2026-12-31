"""On-device route planning and rerouting with Valhalla (no network)."""
import logging
import time
from concurrent.futures import ThreadPoolExecutor

from .route import Route

log = logging.getLogger(__name__)

# Valhalla maneuver type -> HUD turn icon. Types not listed need no instruction
# (start, continue, road name change, leaving a roundabout, straight on).
TURNS = {4: "arrive", 5: "arrive", 6: "arrive", 9: "slight right", 10: "right", 11: "sharp right",
         12: "uturn", 13: "uturn", 14: "sharp left", 15: "left", 16: "slight left",
         18: "slight right", 19: "slight left", 20: "slight right", 21: "slight left",
         23: "slight right", 24: "slight left", 25: "straight", 26: "roundabout",
         37: "slight right", 38: "slight left"}
RAMPS = {17, 18, 19, 20, 21}

OFF_ROUTE_S = 4.0      # ignore short GPS wobble
RETRY_S = 10.0         # wait this long after a failed attempt


class NoRoute(Exception):
    """No road route exists, or a point is outside the offline region."""


def decode_polyline(text):
    """Google polyline with 6 decimals -> [(lat, lon)]."""
    out, lat, lon, i = [], 0, 0, 0
    while i < len(text):
        deltas = []
        for _ in range(2):
            value = shift = 0
            while True:
                b = ord(text[i]) - 63
                i += 1
                value |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            deltas.append((value >> 1) ^ -(value & 1))
        lat, lon = lat + deltas[0], lon + deltas[1]
        out.append((lat / 1e6, lon / 1e6))
    return out


def _maneuver_text(m, turn, destination):
    if turn == "arrive":
        return destination
    sign = m.get("sign", {})
    names = m.get("begin_street_names") or m.get("street_names") or [
        e["text"] for key in ("exit_toward_elements", "exit_branch_elements")
        for e in sign.get(key, [])]
    road = " / ".join(names[:2])
    if turn == "roundabout":
        exit_no = m.get("roundabout_exit_count")
        return ", ".join(filter(None, (f"Exit {exit_no}" if exit_no else "Roundabout", road)))
    return road or ("Take the ramp" if m["type"] in RAMPS else f"{turn.capitalize()} ahead")


class Router:
    """Plans motorcycle routes from the data built by tools/build_routing.py."""

    def __init__(self, tiles_tar):
        import valhalla  # optional: the HUD still runs without routing
        self._error = valhalla.ValhallaError
        cfg = valhalla.get_config(tile_extract=tiles_tar, tile_dir="")
        cfg["mjolnir"]["max_cache_size"] = 100_000_000  # default is 1 GB; the Radxa has 2
        self._actor = valhalla.Actor(cfg)

    def plan(self, start, end, name="Destination", heading=None):
        """Blocking. start/end are (lat, lon); heading avoids a needless U-turn."""
        origin = {"lat": start[0], "lon": start[1]}
        if heading is not None:
            origin.update(heading=round(heading) % 360, heading_tolerance=60)
        try:
            trip = self._actor.route({
                "locations": [origin, {"lat": end[0], "lon": end[1]}],
                "costing": "motorcycle", "units": "kilometers", "language": "en-US",
            })["trip"]
        except self._error as exc:
            raise NoRoute(str(exc)) from exc
        leg = trip["legs"][0]
        points = decode_polyline(leg["shape"])
        turns = []
        for m in leg["maneuvers"]:
            turn = TURNS.get(m["type"])
            if turn:
                lat, lon = points[m["begin_shape_index"]]
                turns.append((lat, lon, turn, _maneuver_text(m, turn, name)))
        try:
            return Route(points, turns, [(*end, name)], name, trip["summary"]["time"])
        except ValueError as exc:
            raise NoRoute("already at the destination") from exc


class Navigator:
    """Keeps a route to one destination and replans when the rider leaves it.

    Call update() from the UI loop. Planning runs on a worker thread.
    """

    def __init__(self, router, route=None, clock=time.monotonic):
        self.router, self.route = router, route
        self.destination = None
        self.error = ""
        self._clock = clock
        self._pool = ThreadPoolExecutor(1, "router") if router else None
        self._job = None
        self._off_since = None
        self._retry_at = 0.0

    @property
    def planning(self):
        return self._job is not None

    def go_to(self, position, destination, name):
        self.destination = destination, name
        self.route = None  # never keep guiding to the previous destination
        self._off_since = None
        self._request(position, None)

    def stop(self):
        self.route = self.destination = self._job = self._off_since = None
        self.error = ""

    def _request(self, position, heading):
        (end, name) = self.destination
        # A newer request simply replaces the older one; its result is ignored.
        self._job = self._pool.submit(self.router.plan, position, end, name, heading)

    def update(self, position, heading, off_route):
        """Returns True when self.route has just been replaced."""
        now, changed = self._clock(), False
        if self._job and self._job.done():
            job, self._job = self._job, None
            try:
                self.route, self.error, changed = job.result(), "", True
                off_route = False  # it described the old route
            except NoRoute as exc:
                self.error, self._retry_at = str(exc), now + RETRY_S
            except Exception:
                log.exception("route planning failed")
                self.error, self._retry_at = "Route planning failed", now + RETRY_S
        if not off_route:
            self._off_since = None
        elif self._off_since is None:
            self._off_since = now
        elif (self.destination and self._job is None and now >= self._retry_at
              and now - self._off_since >= OFF_ROUTE_S):
            self._request(position, heading)
        return changed

    def close(self):
        if self._pool:
            self._pool.shutdown(wait=True, cancel_futures=True)
