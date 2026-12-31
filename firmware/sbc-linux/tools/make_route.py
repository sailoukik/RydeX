#!/usr/bin/env python3
"""Plan a road route at home and save it as GPX with turn instructions.

Uses the public OSRM demo server, so this needs internet and sends it the start
and end coordinates. The HUD itself only reads the GPX. Light use only.

  tools/make_route.py "Charminar" 17.3616,78.4747 "Ananthagiri Hills" 17.3120,77.8630 routes/out.gpx
"""
import json
import sys
import urllib.request
import xml.etree.ElementTree as ET

SKIP = {"depart", "new name", "exit roundabout", "exit rotary", "notification"}


def turn_of(step):
    man = step["maneuver"]
    kind, mod = man["type"], man.get("modifier", "straight")
    if kind == "arrive":
        return "arrive"
    if kind in ("roundabout", "rotary"):
        return "roundabout"
    if kind in SKIP or (kind in ("turn", "continue") and mod == "straight"):
        return None
    return mod


def text_of(step, turn, end):
    if turn == "arrive":
        return end
    road = step.get("ref") or step.get("name") or step.get("destinations")
    if not road:
        ramp = step["maneuver"]["type"] in ("on ramp", "off ramp")
        road = "Take the ramp" if ramp else f"{turn.capitalize()} ahead"
    exit_no = step["maneuver"].get("exit")
    return f"Exit {exit_no}, {road}" if turn == "roundabout" and exit_no else road


def main(start, a, end, b, out):
    (alat, alon), (blat, blon) = (tuple(map(float, s.split(","))) for s in (a, b))
    url = (f"https://router.project-osrm.org/route/v1/driving/{alon},{alat};{blon},{blat}"
           "?overview=full&geometries=geojson&steps=true")
    req = urllib.request.Request(url, headers={"User-Agent": "gpx-route-tool"})
    with urllib.request.urlopen(req, timeout=40) as r:
        route = json.load(r)["routes"][0]

    gpx = ET.Element("gpx", version="1.1", creator="RydeX make_route.py",
                     xmlns="http://www.topografix.com/GPX/1/1")
    meta = ET.SubElement(gpx, "metadata")
    ET.SubElement(meta, "name").text = f"{start} to {end}"
    ET.SubElement(meta, "desc").text = "Route data (c) OpenStreetMap contributors, ODbL. Routed by OSRM."

    def pt(parent, tag, lat, lon, **kids):
        el = ET.SubElement(parent, tag, lat=f"{lat:.6f}", lon=f"{lon:.6f}")
        for k, v in kids.items():
            ET.SubElement(el, k).text = v

    pt(gpx, "wpt", alat, alon, name=start)
    pt(gpx, "wpt", blat, blon, name=end)
    rte = ET.SubElement(gpx, "rte")
    for step in route["legs"][0]["steps"]:
        turn = turn_of(step)
        if turn:
            lon, lat = step["maneuver"]["location"]
            pt(rte, "rtept", lat, lon, name=text_of(step, turn, end), type=turn)
    trk = ET.SubElement(gpx, "trk")
    ET.SubElement(trk, "name").text = f"{start} to {end}"
    seg = ET.SubElement(trk, "trkseg")
    for lon, lat in route["geometry"]["coordinates"]:
        pt(seg, "trkpt", lat, lon)
    ET.indent(gpx)
    ET.ElementTree(gpx).write(out, encoding="utf-8", xml_declaration=True)
    print(f"{out}: {route['distance'] / 1000:.1f} km, {len(rte)} instructions")


if __name__ == "__main__":
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    main(*sys.argv[1:])
