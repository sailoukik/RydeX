"""Offline place search: nearest by category, and by name one letter at a time.

The database is built from the offline map file itself (tools/build_places.py),
so it needs no extra download and always matches the map.
"""
import math
import sqlite3
import unicodedata
from typing import NamedTuple

from .geo import distance_m

# menu label -> kinds in the map data
CATEGORIES = {
    "Fuel": ("fuel",),
    "Hospital": ("hospital",),
    "Bike repair": ("motorcycle_repair", "motorcycle", "car_repair", "tyres"),
    "Food": ("restaurant", "fast_food", "cafe", "food_court"),
    "Police": ("police",),
    "ATM": ("atm",),
    "Hotel": ("hotel", "guest_house", "motel"),
}
# Fixtures and indoor bits nobody navigates to by name
SKIP_KINDS = {"street_lamp", "tree", "shrub", "crossing", "bench", "stop", "switch",
              "traffic_signals", "childcare", "parking_entrance", "toilets", "fixme", "yes"}
RANKS = {"city": 0, "town": 1, "suburb": 2, "village": 2, "attraction": 2, "station": 2,
         "aerodrome": 1, "neighbourhood": 3, "hamlet": 3}
OTHER_RANK = 4
SAME_PLACE_M = 400


class Place(NamedTuple):
    name: str
    kind: str
    lat: float
    lon: float
    dist: float    # straight-line metres from the rider


def normalise(text):
    """'Café  Níloufer-2' -> 'cafe niloufer 2': what the letter picker can type."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())


def build(path, rows):
    """rows: iterable of (name, kind, rank, lat, lon). Returns the number stored."""
    db = sqlite3.connect(path)
    with db:
        db.executescript("""
            CREATE TABLE place(id INTEGER PRIMARY KEY, name TEXT, kind TEXT, rank INT, lat REAL, lon REAL);
            CREATE TABLE word(text TEXT, place INT, start INT);""")
        seen, n = {}, 0
        for name, kind, rank, lat, lon in sorted(rows):
            # The same place is often mapped both as a point and as an area.
            near = seen.setdefault((name, kind), [])
            if any(distance_m(lat, lon, *p) < SAME_PLACE_M / 4 for p in near):
                continue
            near.append((lat, lon))
            n += 1
            db.execute("INSERT INTO place VALUES(?,?,?,?,?,?)", (n, name, kind, rank, lat, lon))
            words = normalise(name).split()
            # Every word start is searchable, so "fort" also finds "Golconda Fort".
            db.executemany("INSERT INTO word VALUES(?,?,?)",
                           ((" ".join(words[i:]), n, i) for i in range(len(words))))
        db.executescript("CREATE INDEX word_text ON word(text, place, start);"
                         "CREATE INDEX place_kind ON place(kind);")
    db.close()
    return n


class Places:
    def __init__(self, path):
        # mode=ro: a missing file must be an error, not a new empty database
        self._db = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
        self._db.execute("SELECT 1 FROM place LIMIT 1")

    def close(self):
        self._db.close()

    def nearest(self, category, lat, lon, limit=20):
        kinds = CATEGORIES[category]
        rows = self._db.execute(
            f"SELECT name, kind, lat, lon FROM place WHERE kind IN ({','.join('?' * len(kinds))})", kinds)
        found = sorted((Place(*r, distance_m(lat, lon, r[2], r[3])) for r in rows),
                       key=lambda p: p.dist)
        return found[:limit]

    def search(self, typed, lat, lon, limit=20):
        """Places with a word starting with `typed`, best first."""
        if not typed.strip():
            return []
        rows = self._db.execute(
            "SELECT name, kind, lat, lon, rank, min(start), min(text) FROM word JOIN place"
            " ON place.id = word.place WHERE text >= ? AND text < ? GROUP BY place.id",
            (typed, typed + "\x7f"))
        scored = []
        for name, kind, plat, plon, rank, start, text in rows:
            d = distance_m(lat, lon, plat, plon)
            exact = start == 0 and text == typed.strip()
            score = (not exact) * 2 + (start > 0) * 1.5 + rank * 0.7 + math.log2(1 + d / 1000) * 0.6
            scored.append((score, Place(name, kind, plat, plon, d)))
        out = []
        for _, p in sorted(scored):
            if not any(p.name == o.name and distance_m(p.lat, p.lon, o.lat, o.lon) < SAME_PLACE_M
                       for o in out):
                out.append(p)
                if len(out) == limit:
                    break
        return out

    def next_letters(self, typed):
        """Characters that still lead to a place, in A-Z then 0-9 order; ' ' is last."""
        n = len(typed) + 1
        rows = self._db.execute("SELECT DISTINCT substr(text, ?, 1) FROM word WHERE text >= ? AND text < ?",
                                (n, typed, typed + "\x7f"))
        return sorted((r[0] for r in rows if r[0]), key=lambda c: (c == " ", c.isdigit(), c))
