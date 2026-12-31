#!/usr/bin/env python3
"""Build the offline place-search database from an offline map file.

  python3 tools/build_places.py maps/hyderabad.pmtiles     ->  maps/hyderabad.places.sqlite
"""
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rydex_hud import mvt
from rydex_hud.geo import mercator
from rydex_hud.places import CATEGORIES, OTHER_RANK, RANKS, SKIP_KINDS, build, normalise
from rydex_hud.pmtiles import PMTiles

CATEGORY_KINDS = {k for kinds in CATEGORIES.values() for k in kinds}


def lat_lon(x, y, n):
    return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n)))), x / n * 360 - 180


def read_column(path, z, x, y0, y1):
    archive, rows = PMTiles(path), []
    for y in range(y0, y1 + 1):
        data = archive.get(z, x, y)
        for extent, feats in (mvt.decode(data, {"pois", "places"}).values() if data else ()):
            for f in feats:
                kind, detail = f.props.get("kind"), f.props.get("kind_detail")
                if f.kind != mvt.POINT or not f.parts or not kind or kind in SKIP_KINDS:
                    continue
                px, py = f.parts[0][0]
                if not (0 <= px < extent and 0 <= py < extent):
                    continue  # the neighbouring tile owns it
                name = f.props.get("name:en") or f.props.get("name")
                if not name or not normalise(name):
                    if kind not in CATEGORY_KINDS:
                        continue
                    name = name or ("ATM" if kind == "atm" else kind.replace("_", " ").capitalize())
                if kind in ("locality", "neighbourhood"):
                    kind = detail or kind
                lat, lon = lat_lon(x + px / extent, y + py / extent, 1 << z)
                rows.append((name, kind, RANKS.get(kind, OTHER_RANK), lat, lon))
    return rows


def main(src):
    archive = PMTiles(src)
    w, s, e, n = archive.bounds
    z = archive.max_zoom
    (x0, y0), (x1, y1) = (tuple(int(v * (1 << z)) for v in mercator(*p)) for p in ((n, w), (s, e)))
    with ProcessPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        jobs = [pool.submit(read_column, src, z, x, y0, y1) for x in range(x0, x1 + 1)]
        rows = [r for j in jobs for r in j.result()]
    out = Path(src).with_suffix(".places.sqlite")
    part = out.with_suffix(".part")
    part.unlink(missing_ok=True)
    count = build(part, rows)
    part.replace(out)
    print(f"{out}: {count} places, {out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
