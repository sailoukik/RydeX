"""The real-data tests need pyvalhalla and maps/hyderabad-routing (tools/build_routing.py)."""
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rydex_hud.geo import distance_m
from rydex_hud.route import Route
from rydex_hud.router import OFF_ROUTE_S, RETRY_S, Navigator, NoRoute, Router, decode_polyline

TILES = ROOT / "maps/hyderabad-routing/tiles.tar"
try:
    import valhalla
except ImportError:
    valhalla = None
CHARMINAR, ANANTHAGIRI = (17.3616, 78.4747), (17.3120, 77.8630)


class FakeRouter:
    def __init__(self):
        self.calls, self.fail = [], None

    def plan(self, start, end, name, heading=None):
        self.calls.append((start, end, name, heading))
        if self.fail:
            raise self.fail
        return Route([start, end], name=name)


class NavigatorTest(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.router = FakeRouter()
        self.nav = Navigator(self.router, clock=lambda: self.now)
        self.addCleanup(self.nav.close)

    def settle(self, off=False):
        if self.nav._job:
            self.nav._job.exception(5)
        return self.nav.update((17.0, 78.0), 90, off)

    def start(self):
        self.nav.go_to((17.0, 78.0), (17.1, 78.0), "Home")
        self.assertTrue(self.nav.planning)
        self.assertTrue(self.settle())

    def test_reroutes_only_after_staying_off_route(self):
        self.start()
        self.assertFalse(self.settle(True))
        self.now += OFF_ROUTE_S - 0.1
        self.settle(True)
        self.settle(False)              # wobble back resets the timer
        self.now += 1
        self.settle(True)
        self.assertEqual(len(self.router.calls), 1)
        self.now += OFF_ROUTE_S
        self.settle(True)
        self.assertTrue(self.settle(True))
        self.assertEqual(self.router.calls[-1], ((17.0, 78.0), (17.1, 78.0), "Home", 90))
        self.settle(False)
        self.assertEqual(len(self.router.calls), 2)

    def test_failure_keeps_route_and_backs_off(self):
        self.start()
        old = self.nav.route
        for exc, text in ((NoRoute("no road"), "no road"), (RuntimeError("x"), "Route planning failed")):
            self.router.fail = exc
            self.settle(False)  # each round starts back on the route
            self.now += RETRY_S
            self.settle(True)
            self.now += OFF_ROUTE_S
            self.settle(True)
            if text == "no road":
                self.assertFalse(self.settle(True))
            else:
                with self.assertLogs("rydex_hud.router", "ERROR"):
                    self.assertFalse(self.settle(True))
            self.assertEqual((self.nav.error, self.nav.route), (text, old))
            n = len(self.router.calls)
            self.now += RETRY_S - 1
            self.settle(True)
            self.assertEqual(len(self.router.calls), n)
        self.router.fail = None
        self.now += 2
        self.settle(True)
        self.assertTrue(self.settle(True))
        self.assertEqual(self.nav.error, "")

    def test_new_destination_drops_old_route(self):
        self.start()
        self.nav.go_to((17.0, 78.0), (17.2, 78.0), "Fort")
        self.assertIsNone(self.nav.route)
        self.settle()
        self.assertEqual(self.nav.route.name, "Fort")


class PolylineTest(unittest.TestCase):
    def test_known_value(self):
        # Google's documented example, whose 5-decimal digits read as 6-decimal here.
        got = decode_polyline("_p~iF~ps|U_ulLnnqC_mqNvxq`@")
        for g, want in zip(got, ((3.85, -12.02), (4.07, -12.095), (4.3252, -12.6453)), strict=True):
            self.assertAlmostEqual(g[0], want[0])
            self.assertAlmostEqual(g[1], want[1])


@unittest.skipUnless(valhalla and TILES.exists(), "routing data or pyvalhalla missing")
class HyderabadTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.router = Router(TILES)

    def test_long_route(self):
        r = self.router.plan(CHARMINAR, ANANTHAGIRI, "Ananthagiri Hills")
        self.assertTrue(70_000 < r.length < 100_000, r.length)
        self.assertLess(distance_m(*r.points[-1], *ANANTHAGIRI), 300)
        self.assertEqual(r.maneuvers[-1][1:], ("arrive", "Ananthagiri Hills"))
        dists = [m.dist for m in r.maneuvers]
        self.assertEqual(dists, sorted(dists))
        self.assertGreater(r.seconds, 3600)

    def test_traffic_keeps_left(self):
        """The build must know this is India, or turn costs assume the wrong side."""
        spot = self.router._actor.locate({"locations": [{"lat": 17.3616, "lon": 78.4747}],
                                          "costing": "motorcycle", "verbose": True})
        self.assertFalse(spot[0]["nodes"][0]["drive_on_right"])

    def test_avoids_outer_ring_road(self):
        """OSM closes the ORR main carriageway to motorcycles; cars may use it."""
        a, b = (17.3930, 78.3390), (17.2400, 78.4290)  # Narsingi to Shamshabad
        names = {}
        for costing in ("auto", "motorcycle"):
            trip = self.router._actor.route({"costing": costing, "locations": [
                {"lat": p[0], "lon": p[1]} for p in (a, b)]})["trip"]
            names[costing] = {n for m in trip["legs"][0]["maneuvers"] if m["length"] > 1
                              for n in m.get("street_names", [])}
        self.assertIn("ORR", names["auto"])
        self.assertNotIn("ORR", names["motorcycle"])

    def test_outside_region(self):
        for end in ((28.61, 77.20), (0.0, 0.0)):
            with self.assertRaises(NoRoute):
                self.router.plan(CHARMINAR, end)

    def test_reroute_reaches_same_destination(self):
        first = self.router.plan(CHARMINAR, ANANTHAGIRI)
        lat, lon, brg = first.at(5000)
        again = self.router.plan((lat + 0.01, lon), ANANTHAGIRI, heading=brg)
        self.assertLess(distance_m(*again.points[-1], *first.points[-1]), 5)

    def test_usable_from_worker_thread(self):
        got = []
        t = threading.Thread(target=lambda: got.append(self.router.plan(CHARMINAR, ANANTHAGIRI)))
        t.start()
        t.join(30)
        self.assertEqual(len(got), 1)


if __name__ == "__main__":
    unittest.main()
