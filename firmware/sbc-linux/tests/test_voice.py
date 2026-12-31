import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rydex_hud.menu import MUTE, UNMUTE, DestinationMenu
from rydex_hud.prompts import PromptPlanner, action, spoken_distance, spoken_road
from rydex_hud.route import Maneuver, Route
from rydex_hud.speech import Speaker


def straight(length_m, turns=(), name="Fort"):
    """A northbound route with turns at the given distances."""
    k = 1 / 111195.08
    pts = [(17 + d * k, 78.0) for d in range(0, length_m + 1, 50)]
    return Route(pts, [(17 + d * k, 78.0, t, x) for d, t, x in turns], (), name)


def run(route, kmh, start=0, planner=None, **kw):
    """Ride it at 10 frames a second; returns [(distance, text, urgent)]."""
    planner, out, last, d = planner or PromptPlanner(), [], None, start
    while d <= route.length:
        lat, lon, _ = route.at(d)
        pr = route.progress(lat, lon, last)
        last = pr.dist
        p = planner.update(route, pr, kmh, **kw)
        if p:
            out.append((round(d), *p))
        d += kmh / 36
    return out


class WordsTest(unittest.TestCase):
    def test_phrases(self):
        self.assertEqual(spoken_road("NH163 / AH43"), "N H 163")
        self.assertEqual(spoken_road("NH161AA"), "N H 161 A A")
        self.assertEqual(spoken_road("ORR"), "O R R")
        self.assertEqual(spoken_road("tumkur-hyd rd"), "tumkur-hyd Road")
        self.assertEqual([spoken_distance(m) for m in (20, 180, 320, 951, 1540, 81600)],
                         ["50 metres", "200 metres", "300 metres", "1 kilometre", "1.5 kilometres",
                          "82 kilometres"])
        for turn, text, want in (
                ("left", "NH163", "turn left onto N H 163"), ("left", "Left ahead", "turn left"),
                ("slight right", "Take the ramp", "take the ramp on the right"),
                ("roundabout", "Exit 2, NH163", "at the roundabout, take the second exit onto N H 163"),
                ("roundabout", "Exit 9", "at the roundabout, take the number 9 exit"),
                ("roundabout", "Roundabout", "enter the roundabout"),
                ("arrive", "Golconda Fort", "you will arrive at Golconda Fort")):
            self.assertEqual(action(Maneuver(0, turn, text)), want)


class PlannerTest(unittest.TestCase):
    def test_full_ride(self):
        r = straight(4000, [(2000, "left", "NH163"), (2100, "right", "Fort Road"), (4000, "arrive", "Fort")])
        said = run(r, 60)
        self.assertEqual([t for _, t, _ in said], [
            "Starting route to Fort, 4 kilometres.",
            "In 1 kilometre, turn left onto N H 163.",
            "In 250 metres, turn left onto N H 163, then turn right.",
            "Turn left, then turn right.",
            "Turn right.",
            "In 1 kilometre, you will arrive at Fort.",
            "In 250 metres, you will arrive at Fort.",
            "You have arrived."])
        self.assertEqual([u for *_, u in said], [False, False, False, True, True, False, False, False])
        self.assertTrue(1925 < said[3][0] < 1945, said[3])  # about 4 s before the turn

    def test_every_turn_is_called_on_the_real_route(self):
        r = Route.load(ROOT / "routes/charminar-ananthagiri.gpx")
        for kmh in (30, 90):
            urgent = [t for _, t, u in run(r, kmh) if u]
            turns = [m for m in r.maneuvers if m.turn != "arrive"]
            distinct = {round(m.dist) for m in turns if m.dist > 6}
            self.assertGreaterEqual(len(urgent), len(distinct) - 3)
            self.assertTrue(all(t and t.endswith(".") for t in urgent))

    def test_busy_only_lets_turn_now_through(self):
        r = straight(1000, [(600, "left", "X")])
        p = PromptPlanner()
        pr = r.progress(*r.at(0)[:2])
        self.assertIsNone(p.update(r, pr, 50, busy=True))
        self.assertIn("Starting", p.update(r, pr, 50).text)
        said = run(r, 50, planner=p, busy=True)
        self.assertEqual([(t, u) for _, t, u in said], [("Turn left.", True)])

    def test_events(self):
        r, p = straight(3000), PromptPlanner()
        on, off = r.progress(17.001, 78.0), r.progress(17.001, 78.01)
        def say(*a, **k):
            got = p.update(*a, **k)
            return got and got.text
        say(r, on, 40, gps_ok=True)
        self.assertEqual(say(r, off, 40, gps_ok=True), "You have left the route.")
        self.assertIsNone(say(r, off, 40, gps_ok=True))
        r2 = straight(2000)
        self.assertEqual(say(r2, on, 40, gps_ok=True), "New route.")
        self.assertEqual(say(r2, on, 40, gps_ok=False), "GPS signal lost.")
        self.assertIsNone(say(r2, on, 40, gps_ok=False))
        self.assertEqual(say(r2, on, 40, error="x", gps_ok=True), "Sorry, no route found.")
        self.assertIsNone(say(r2, on, 40, error="x", gps_ok=True))
        self.assertIsNone(say(None, None, 40))
        self.assertIn("Starting", say(r, on, 40))


class SpeakerTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.log = Path(d.name) / "log"
        self.log.touch()
        player = Path(d.name) / "player"
        # Stand-in for pw-play: logs the text, then "plays" for as long as it says.
        player.write_text('#!/bin/sh\ncat "$1" >> "%s"\nexec sleep "$(tail -c 4 "$1")"\n' % self.log)
        player.chmod(0o755)
        self.made = []
        self.player = [str(player)]

    def speaker(self, load=None):
        def synth(text, path):
            self.made.append(text)
            path.write_text(text + "\n" + ("5.00" if "long" in text else "0.05"))
        s = Speaker(load or (lambda: synth), self.player)
        self.addCleanup(s.close)
        return s

    def wait(self, cond):
        end = time.monotonic() + 3
        while not cond() and time.monotonic() < end:
            time.sleep(0.005)
        self.assertTrue(cond())

    def heard(self):
        return [w for w in self.log.read_text().replace("5.00", "\n").replace("0.05", "\n").split("\n") if w]

    def test_urgent_interrupts_and_busy(self):
        s = self.speaker()
        self.wait(lambda: not s.busy)
        s.say("long story")
        self.assertTrue(s.busy)
        self.wait(lambda: self.heard())
        t = time.monotonic()
        s.say("Turn left.", urgent=True)
        self.wait(lambda: "Turn left." in self.heard())
        self.assertLess(time.monotonic() - t, 1)
        self.wait(lambda: not s.busy)

    def test_prepared_speech_is_reused(self):
        s = self.speaker()
        s.prepare("Turn left.")
        self.wait(lambda: self.made)
        s.prepare("Turn left.")
        s.say("Turn left.")
        self.wait(lambda: self.heard())
        self.assertEqual(self.made, ["Turn left."])

    def test_mute_silences_now(self):
        s = self.speaker()
        s.say("long story")
        self.wait(lambda: s._proc)
        s.set_muted(True)
        self.assertFalse(s.busy)
        self.wait(lambda: s._proc is None)
        s.say("hello")
        s.set_muted(False)
        s.say("again")
        self.wait(lambda: "again" in self.heard())
        self.assertNotIn("hello", self.heard())

    def test_broken_voice_does_not_block(self):
        def broken():
            raise ImportError("no piper")
        with self.assertLogs("rydex_hud.speech", "WARNING"):
            s = self.speaker(broken)
            self.wait(lambda: s.error)
        self.assertFalse(s.busy)
        s.say("x")


class MenuTest(unittest.TestCase):
    def test_mute_entry(self):
        m = DestinationMenu(None)
        m.open(0, 0, False)
        self.assertNotIn(MUTE, m.items)
        for muted, label in ((False, MUTE), (True, UNMUTE)):
            m.muted = muted
            m.open(0, 0, False)
            m.index = m.items.index(label)
            self.assertEqual(m.action(80), label)
            self.assertFalse(m.is_open)


if __name__ == "__main__":
    unittest.main()
