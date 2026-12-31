import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rydex_hud.geo import angle_diff, bearing_deg, distance_m
from rydex_hud.route import Route


class RouteTest(unittest.TestCase):
    def test_geo(self):
        self.assertAlmostEqual(distance_m(17, 78, 18, 78), 111195, delta=5)
        self.assertAlmostEqual(bearing_deg(17, 78, 17, 78.01), 90, delta=0.01)
        self.assertEqual(angle_diff(350, 10), -20)
        self.assertEqual(angle_diff(10, 350), 20)

    def test_progress_and_off_route(self):
        r = Route([(17.0, 78.0), (17.01, 78.0), (17.01, 78.01)], [(17.01, 78.0, "right", "NH163")])
        lat, lon, brg = r.at(500)
        self.assertAlmostEqual(brg, 0)
        pr = r.progress(lat, lon)
        self.assertAlmostEqual(pr.dist, 500, delta=1)
        self.assertEqual((pr.next.turn, pr.off_route), ("right", False))
        self.assertAlmostEqual(pr.to_next, 1112 - 500, delta=2)
        self.assertIsNone(r.progress(17.01, 78.005, pr.dist).next)
        off = r.progress(17.005, 77.998)
        self.assertTrue(off.off_route)
        self.assertAlmostEqual(off.offset, 213, delta=2)

    def test_out_and_back_keeps_direction(self):
        """Riding home on the same road must not jump back to the outbound leg."""
        r = Route([(17.0, 78.0), (17.1, 78.0), (17.0, 78.0)])
        for d in range(0, int(r.length), 400):
            last = d - 400 if d else None
            self.assertAlmostEqual(r.progress(*r.at(d)[:2], last).dist, d, delta=401 if
                                   abs(d - r.length / 2) < 400 else 1)

    def test_loads_gpx_variants(self):
        body = '<rte><name>R</name><rtept lat="17" lon="78"/><rtept lat="17.1" lon="78"/></rte>'
        for ns in ("", ' xmlns="http://www.topografix.com/GPX/1/0"'):
            r = self.load(f"<gpx{ns}>{body}</gpx>")
            self.assertEqual((r.name, len(r.points), r.maneuvers), ("R", 2, []))
        for bad in ("<gpx></gpx>", '<gpx><trkpt lat="99" lon="1"/><trkpt lat="1" lon="1"/></gpx>'):
            with self.assertRaises(ValueError):
                self.load(bad)

    def load(self, xml):
        with tempfile.NamedTemporaryFile("w", suffix=".gpx") as f:
            f.write(xml)
            f.flush()
            return Route.load(f.name)

    def test_bundled_route_end_to_end(self):
        r = Route.load(ROOT / "routes/charminar-ananthagiri.gpx")
        self.assertAlmostEqual(r.length, 80209, delta=300)
        dists = [m.dist for m in r.maneuvers]
        self.assertEqual(dists, sorted(dists))
        self.assertEqual(r.maneuvers[-1].turn, "arrive")
        self.assertAlmostEqual(dists[-1], r.length, delta=5)
        last = 0.0
        for d in range(0, int(r.length), 50):
            pr = r.progress(*r.at(d)[:2], last)
            self.assertLess(pr.offset, 1)
            self.assertAlmostEqual(pr.dist, d, delta=60)
            last = pr.dist


if __name__ == "__main__":
    unittest.main()
