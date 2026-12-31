#!/usr/bin/env python3
"""Turn part of a GPX ride into a realistic 1 Hz NMEA log for testing without a receiver.

  python3 tools/make_nmea.py routes/charminar-ananthagiri.gpx START_KM LENGTH_KM KMH out.nmea

Adds a few metres of drifting error and a 12 s signal loss halfway. This is
synthetic data, not a real recording.
"""
import math
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rydex_hud.route import Route

START_UTC = 1798700400  # 2026-12-31 07:00 UTC


def sentence(body):
    total = 0
    for c in body.encode():
        total ^= c
    return f"${body}*{total:02X}\r\n"


def dm(value, width):
    deg, minutes = divmod(round(abs(value) * 60, 5), 60)
    return f"{int(deg):0{width}d}{minutes:08.5f}"


def ride(route, start_m, length_m, kmh, seed=1, gap_s=12):
    rng, out = random.Random(seed), []
    seconds = int(length_m / (kmh / 3.6))
    east = north = 0.0
    for t in range(seconds + 1):
        lat, lon, brg = route.at(start_m + t * kmh / 3.6)
        # Real GPS error wanders slowly rather than jumping about.
        east, north = (0.9 * v + rng.gauss(0, 1.5) for v in (east, north))
        lat += north / 111195
        lon += east / (111195 * math.cos(math.radians(lat)))
        clock = time.gmtime(START_UTC + t)
        hms, day = time.strftime("%H%M%S.00", clock), time.strftime("%d%m%y", clock)
        if abs(t - seconds / 2) < gap_s / 2:
            out += [sentence(f"GNRMC,{hms},V,,,,,,,{day},,,N"), sentence(f"GNGGA,{hms},,,,,0,00,99.99,,,,,,")]
            continue
        pos = f"{dm(lat, 2)},{'N' if lat >= 0 else 'S'},{dm(lon, 3)},{'E' if lon >= 0 else 'W'}"
        speed = kmh / 1.852 + rng.gauss(0, 0.2)
        out += [sentence(f"GNRMC,{hms},A,{pos},{speed:.3f},{(brg + rng.gauss(0, 2)) % 360:.2f},{day},,,A"),
                sentence(f"GNGGA,{hms},{pos},1,14,0.80,520.0,M,-76.0,M,,")]
    return "".join(out)


if __name__ == "__main__":
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    gpx, start, length, kmh, dest = sys.argv[1:]
    text = ride(Route.load(gpx), float(start) * 1000, float(length) * 1000, float(kmh))
    Path(dest).write_text(text, newline="")
    print(f"{dest}: {text.count('RMC')} s")
