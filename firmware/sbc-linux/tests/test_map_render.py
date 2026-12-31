"""Needs PySide6. The city tests also need maps/hyderabad.pmtiles (tools/fetch_map.sh)."""
import os
import sys
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import QPointF, QRect
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from rydex_hud.map_render import MapRenderer, View
from rydex_hud.pmtiles import PMTiles

app = QApplication.instance() or QApplication([])
MAP = ROOT / "maps/hyderabad.pmtiles"
RECT, ANCHOR = QRect(0, 0, 800, 434), QPointF(430, 315)
CHARMINAR = (17.3616, 78.4747)


def paint(renderer, lat, lon, zoom, bearing):
    img = QImage(800, 434, QImage.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    t = time.perf_counter()
    renderer.paint(p, RECT, lat, lon, zoom, bearing, ANCHOR)
    ms = (time.perf_counter() - t) * 1000
    p.end()
    return img, ms


def mismatch(a, b):
    """Share of sampled pixels that differ clearly."""
    bad = total = 0
    for x in range(5, 795, 10):
        for y in range(5, 430, 10):
            ca, cb = a.pixelColor(x, y), b.pixelColor(x, y)
            total += 1
            bad += (abs(ca.red() - cb.red()) + abs(ca.green() - cb.green())
                    + abs(ca.blue() - cb.blue())) > 60
    return bad / total


class BrokenArchive:
    min_zoom, max_zoom = 0, 15

    def get(self, z, x, y):
        return b"\x1a\xff\xff"

    def close(self):
        pass


class RenderTest(unittest.TestCase):
    def test_view_redraw_threshold(self):
        v = View(*CHARMINAR, 15.5, 359, False)
        self.assertFalse(v.moved_too_far(v._replace(bearing=3)))
        self.assertTrue(v.moved_too_far(v._replace(bearing=10)))
        self.assertFalse(v.moved_too_far(v._replace(lat=v.lat + 0.0002)))
        self.assertTrue(v.moved_too_far(v._replace(lat=v.lat + 0.002)))
        self.assertTrue(v.moved_too_far(v._replace(night=True)))

    def test_damaged_tiles_leave_blank_map(self):
        r = MapRenderer(BrokenArchive(), threaded=False)
        with self.assertLogs("rydex_hud.map_render", "ERROR"):
            img, _ = paint(r, *CHARMINAR, 15, 0)
        self.assertEqual(img.pixelColor(10, 10).name(), "#f4f2ec")

    @unittest.skipUnless(MAP.exists(), "offline map not downloaded")
    def test_shifted_image_matches_direct_drawing(self):
        direct = MapRenderer(PMTiles(MAP), threaded=False)
        live = MapRenderer(PMTiles(MAP))
        self.addCleanup(direct.close)
        self.addCleanup(live.close)
        lat, lon = CHARMINAR
        paint(live, lat, lon, 15.5, 150)
        live._job.result(30)
        same = mismatch(paint(live, lat, lon, 15.5, 150)[0], paint(direct, lat, lon, 15.5, 150)[0])
        self.assertLess(same, 0.04)
        # Small move and turn: no redraw, yet the picture must line up with a fresh one.
        frame = live._frame
        moved = paint(live, lat + 0.0003, lon + 0.0002, 15.5, 156)[0]
        self.assertIs(live._frame, frame)
        fresh = paint(direct, lat + 0.0003, lon + 0.0002, 15.5, 156)[0]
        self.assertLess(mismatch(moved, fresh), 0.12)
        # ...and much better than not moving the picture at all.
        self.assertGreater(mismatch(paint(direct, lat, lon, 15.5, 150)[0], fresh), 0.2)


if __name__ == "__main__":
    unittest.main()
