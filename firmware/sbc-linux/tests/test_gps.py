import os
import pty
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from make_nmea import ride, sentence
from rydex_hud.geo import distance_m
from rydex_hud.gps import LOST_AFTER_S, Fix, GpsLog, GpsReceiver, GpsTracker, NmeaParser
from rydex_hud.route import Route

# Real u-blox NEO-M8N output, from the gpsd project's test recordings
UBLOX = (b"$GNRMC,171926.00,A,4404.14063,N,12118.85478,W,0.117,,180315,,,A*76\r\n"
         b"$GNGGA,171926.00,4404.14063,N,12118.85478,W,1,12,0.91,1147.2,M,-21.3,M,,*44\r\n")
NO_FIX = b"$GPRMC,142816.359,V,,,,,,,180708,,,N*4C\r\n"


class ParserTest(unittest.TestCase):
    def test_real_sentences_in_any_chunks(self):
        for n in (1, 13, 500):
            p, out, data = NmeaParser(), [], UBLOX * 2 + NO_FIX
            for i in range(0, len(data), n):
                out += p.feed(data[i:i + n])
            self.assertEqual(p.errors, 0)
            self.assertEqual(len(out), 3)
            self.assertIsNone(out[2])
            f = out[1]
            self.assertAlmostEqual(f.lat, 44.0690105)
            self.assertAlmostEqual(f.lon, -121.3142463)
            self.assertEqual((f.course, f.hdop, f.sats, f.alt_m), (None, 0.91, 12, 1147.2))
            self.assertEqual(f.utc, 1426699166)

    def test_damage(self):
        p = NmeaParser()
        self.assertEqual(p.feed(UBLOX.replace(b"4404", b"4504")), [])  # checksum
        self.assertEqual(p.errors, 2)
        self.assertEqual(len(p.feed(b"\xb5\x62\x01junk" + UBLOX)), 1)   # binary in front
        self.assertEqual(p.feed(b"x" * 5000 + b"\n"), [])
        for body in ("GNRMC,1,A", "GNRMC,071926.00,A,9904.1,N,1.0,E,1,1,180315", "GN", "GNRMC,,A,,,,,,,"):
            self.assertEqual(p.feed(sentence(body).encode()), [], body)


class TrackerTest(unittest.TestCase):
    def setUp(self):
        self.now = 50.0
        self.t = GpsTracker(clock=lambda: self.now)

    def fix(self, lat=17.0, lon=78.0, speed=60.0, course=90.0, **kw):
        return Fix(lat, lon, speed, course, 1000.0, **kw)

    def test_moves_between_fixes_then_stops_guessing(self):
        self.assertIsNone(self.t.position())
        self.assertFalse(self.t.live)
        self.t.update(self.fix())
        self.t.position()
        seen = []
        for _ in range(100):
            self.now += 0.1
            p = self.t.position()
            seen.append(distance_m(17.0, 78.0, p.lat, p.lon))
        self.assertEqual(seen, sorted(seen))
        self.assertAlmostEqual(seen[-1], 25, delta=1)  # 1.5 s at 60 km/h
        self.assertFalse(self.t.live)
        self.assertAlmostEqual(self.t.utc(), 1010.0, places=6)

    def test_heading_held_when_stopped(self):
        self.t.update(self.fix(course=200.0))
        for course in (None, 13.0):
            self.now += 1
            self.t.update(self.fix(speed=1.0, course=course))
            self.assertEqual(self.t.position().heading, 200.0)

    def test_ignores_wild_and_poor_fixes(self):
        self.t.update(self.fix())
        for wild in (self.fix(lat=17.05), self.fix(hdop=20.0), None):
            self.now += 0.5
            self.t.update(wild)
            self.assertEqual(self.t.fix.lat, 17.0)
        for _ in range(2):  # it stays there, so believe it
            self.now += 0.5
            self.t.update(self.fix(lat=17.05))
        self.assertEqual(self.t.fix.lat, 17.05)


class RideTest(unittest.TestCase):
    def test_noisy_ride_with_signal_gap(self):
        route = Route.load(ROOT / "routes/charminar-ananthagiri.gpx")
        now = [0.0]
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "ride.nmea"
            log.write_text(ride(route, 20000, 2000, 60), newline="")
            src = GpsLog(log, clock=lambda: now[0])
        t = GpsTracker(clock=lambda: now[0])
        lost, worst, last = 0, 0.0, None
        for step in range(1200):
            now[0] = step / 10
            for f in src.poll():
                t.update(f)
            p = t.position()
            if not t.live:
                lost += 1
                continue
            lat, lon, brg = route.at(20000 + now[0] * 60 / 3.6)
            if step > 20 and lost == 0:
                worst = max(worst, distance_m(lat, lon, p.lat, p.lon))
                last = route.progress(p.lat, p.lon, last and last.dist)
                self.assertFalse(last.off_route)
        self.assertLess(worst, 30)
        self.assertAlmostEqual(lost / 10, 12 - LOST_AFTER_S + 1, delta=1.5)
        self.assertTrue(t.live)

    def test_receiver_on_serial_port(self):
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        rx = GpsReceiver(os.ttyname(slave), 9600)
        self.addCleanup(rx.close)
        rx.poll()
        os.write(master, UBLOX[:40])
        self.assertEqual(rx.poll(), [])
        os.write(master, UBLOX[40:])
        self.assertEqual(rx.poll()[0].speed_kmh, 0.117 * 1.852)

    def test_log_without_fix_is_rejected(self):
        with tempfile.NamedTemporaryFile() as f:
            f.write(NO_FIX)
            f.flush()
            with self.assertRaises(ValueError):
                GpsLog(Path(f.name))


if __name__ == "__main__":
    unittest.main()
