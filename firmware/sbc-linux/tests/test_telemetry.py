import os
import pty
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rydex_hud import telemetry
from rydex_hud.telemetry import LineParser, SupervisorLink, parse_line

GOOD = b'{"state":"RUNNING","ign_v":14.10,"bat_v":4.12,"bl_pct":85,"sbc_alive":1}\n'


class ParserTest(unittest.TestCase):
    def test_any_chunking(self):
        for n in (1, 7, 50, 1000):
            p, got, data = LineParser(), [], GOOD * 3
            for i in range(0, len(data), n):
                got += p.feed(data[i:i + n])
            self.assertEqual(got, [("RUNNING", 14.1, 4.12, 85, True)] * 3)
            self.assertEqual(p.errors, 0)

    def test_recovers_after_garbage(self):
        p = LineParser()
        self.assertEqual(len(p.feed(GOOD[30:] + b"\xff\x00\n" + GOOD)), 1)
        self.assertEqual(p.errors, 2)
        self.assertEqual(p.feed(b"x" * 2000), [])
        self.assertEqual(p.feed(b"x" * 2000), [])
        self.assertEqual(len(p.feed(b"tail\n" + GOOD)), 1)
        self.assertEqual(p.errors, 3)

    def test_rejects_implausible(self):
        for a, b in ((b"RUNNING", b"NOPE"), (b"14.10", b"nan"), (b"14.10", b"NaN"), (b"14.10", b"99.0"),
                     (b"85", b"101"), (b"4.12", b"null"), (b'"bat_v"', b'"x"')):
            self.assertIsNone(parse_line(GOOD.replace(a, b)), b)
        self.assertIsNone(parse_line(b"[1]"))


class LinkTest(unittest.TestCase):
    def test_pty_stale_and_reconnect(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        path = os.path.join(d.name, "tty")
        link = SupervisorLink(path)
        self.addCleanup(link.close)
        self.assertEqual(link.poll(), [])  # not plugged in yet
        for state in (b"GRACE_STOP", b"BATTERY_RUN", b"RUNNING"):
            master, slave = pty.openpty()
            os.symlink(os.ttyname(slave), path)
            link._port._retry_at = 0
            link.poll()
            os.write(master, GOOD.replace(b"RUNNING", state))
            time.sleep(0.05)
            self.assertEqual([s.state for s in link.poll()], [state.decode()])
            self.assertTrue(link.alive)
            link._last_rx -= telemetry.STALE_AFTER_S
            self.assertFalse(link.alive)
            os.close(slave)
            os.close(master)  # cable pulled
            os.unlink(path)
            link.poll()
            self.assertIsNone(link._port._fd)


if __name__ == "__main__":
    unittest.main()
