#!/usr/bin/env python3
"""Plan a motorcycle route offline and save it as GPX with turn instructions.

  .venv/bin/python tools/make_route.py "Charminar" 17.3616,78.4747 \\
      "Ananthagiri Hills" 17.3120,77.8630 routes/charminar-ananthagiri.gpx
"""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rydex_hud.router import Router


def main(start, a, end, b, out):
    a, b = (tuple(map(float, s.split(","))) for s in (a, b))
    route = Router(ROOT / "maps/hyderabad-routing/tiles.tar").plan(a, b, end)

    gpx = ET.Element("gpx", version="1.1", creator="RydeX make_route.py",
                     xmlns="http://www.topografix.com/GPX/1/1")
    meta = ET.SubElement(gpx, "metadata")
    ET.SubElement(meta, "name").text = f"{start} to {end}"
    ET.SubElement(meta, "desc").text = "Route data (c) OpenStreetMap contributors, ODbL. Routed by Valhalla."

    def pt(parent, tag, lat, lon, **kids):
        el = ET.SubElement(parent, tag, lat=f"{lat:.6f}", lon=f"{lon:.6f}")
        for k, v in kids.items():
            ET.SubElement(el, k).text = v

    pt(gpx, "wpt", *a, name=start)
    pt(gpx, "wpt", *b, name=end)
    rte = ET.SubElement(gpx, "rte")
    for m in route.maneuvers:
        pt(rte, "rtept", *route.at(m.dist)[:2], name=m.text, type=m.turn)
    trk = ET.SubElement(gpx, "trk")
    ET.SubElement(trk, "name").text = f"{start} to {end}"
    seg = ET.SubElement(trk, "trkseg")
    for lat, lon in route.points:
        pt(seg, "trkpt", lat, lon)
    ET.indent(gpx)
    ET.ElementTree(gpx).write(out, encoding="utf-8", xml_declaration=True)
    print(f"{out}: {route.length / 1000:.1f} km, {len(route.maneuvers)} instructions")


if __name__ == "__main__":
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    main(*sys.argv[1:])
