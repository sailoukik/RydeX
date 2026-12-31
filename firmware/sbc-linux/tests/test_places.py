import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rydex_hud.menu import SEARCH, STOP_NAVIGATION, DestinationMenu
from rydex_hud.places import Places, build, normalise

ROWS = [("Golconda Fort", "attraction", 2, 17.383, 78.401), ("Golconda Fort", "attraction", 2, 17.3831, 78.401),
        ("Fort Cafe", "cafe", 4, 17.37, 78.47), ("Café Nïloufer-2", "cafe", 4, 17.40, 78.46),
        ("Indian Oil", "fuel", 4, 17.365, 78.474), ("Indian Oil", "fuel", 4, 17.45, 78.474),
        ("चाय", "cafe", 4, 17.5, 78.4)]
HERE = (17.3616, 78.4747)


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        path = Path(d.name) / "p.sqlite"
        self.count = build(path, ROWS)
        self.places = Places(path)
        self.addCleanup(self.places.close)


class PlacesTest(Base):
    def test_search(self):
        def names(q):
            return [p.name for p in self.places.search(q, *HERE)]
        self.assertEqual(self.count, 6)  # duplicate fort merged
        self.assertEqual(normalise("Café Nïloufer-2"), "cafe niloufer 2")
        self.assertEqual(names("fort"), ["Fort Cafe", "Golconda Fort"])  # name start wins
        self.assertEqual(names("niloufer 2"), ["Café Nïloufer-2"])
        self.assertEqual(len(names("indian")), 2)  # two real pumps stay separate
        self.assertEqual((names(""), names("zz")), ([], []))

    def test_next_letters_only_offer_real_places(self):
        self.assertEqual(self.places.next_letters("fort"), [" "])
        self.assertEqual(self.places.next_letters("niloufer "), ["2"])
        self.assertEqual(self.places.next_letters("golconda fort"), [])
        for c in self.places.next_letters(""):
            self.assertTrue(self.places.search(c, *HERE), c)

    def test_nearest(self):
        got = self.places.nearest("Fuel", *HERE)
        self.assertEqual([round(p.dist) for p in got], sorted(round(p.dist) for p in got))
        self.assertLess(got[0].dist, 500)

    def test_missing_file_is_an_error(self):
        with self.assertRaises(sqlite3.Error):
            Places(Path("/nonexistent/x.sqlite"))


class MenuTest(Base):
    def setUp(self):
        super().setUp()
        self.menu = DestinationMenu(self.places)
        self.menu.open(*HERE, True)

    def pick(self, item, speed=0):
        self.menu.index = self.menu.items.index(item)
        return self.menu.action(speed)

    def test_nearest_fuel_while_riding(self):
        self.assertIsNone(self.pick("Nearest fuel", speed=80))
        self.assertEqual(self.menu.state, "list")
        self.menu.move(-1)  # wraps to the far pump
        self.assertGreater(self.menu.action(80).dist, 5000)
        self.assertFalse(self.menu.is_open)

    def test_spell_with_four_buttons(self):
        self.pick(SEARCH)
        for c in "golconda f":
            self.pick(c)
        self.assertEqual(self.menu.preview[0].name, "Golconda Fort")
        self.pick("DEL")
        self.assertEqual(self.menu.typed, "golconda ")
        self.pick("OK")
        self.menu.back()
        self.assertEqual((self.menu.state, self.menu.typed), ("letters", "golconda "))
        self.menu.type("z")  # dead end ignored
        self.assertEqual(self.menu.typed, "golconda ")
        self.pick("OK")
        self.assertEqual(self.menu.action(0).name, "Golconda Fort")

    def test_spelling_is_locked_while_moving(self):
        self.pick(SEARCH, speed=30)
        self.assertEqual(self.menu.state, "main")
        self.assertIn("Stop", self.menu.notice)
        self.pick(SEARCH)
        self.menu.lock_if_moving(4)
        self.assertEqual(self.menu.state, "letters")
        self.menu.lock_if_moving(30)
        self.assertEqual(self.menu.state, "main")
        self.assertIn(STOP_NAVIGATION, self.menu.items)

    def test_empty_category_back_and_stop(self):
        self.pick("Nearest police")
        self.assertEqual((self.menu.state, self.menu.notice), ("main", "None in the offline map"))
        self.assertEqual(self.pick(STOP_NAVIGATION), STOP_NAVIGATION)
        self.menu.open(*HERE, False)
        self.assertNotIn(STOP_NAVIGATION, self.menu.items)
        self.menu.back()
        self.assertFalse(self.menu.is_open)


if __name__ == "__main__":
    unittest.main()
