#!/usr/bin/env python3
"""Build offline Valhalla routing data for one region.

  .venv/bin/python tools/build_routing.py maps/southern-zone.osm.pbf hyderabad 77.75,17.00,79.00,17.80

Input is any OpenStreetMap .osm.pbf covering the region, for example
https://download.geofabrik.de/asia/india/southern-zone-latest.osm.pbf
Output: maps/<name>-routing/ (tiles.tar). Copy it to the Radxa.
"""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import osmium
import valhalla

MAPS = Path(__file__).resolve().parents[1] / "maps"


def cut_roads(src, dst, box):
    """Keep roads touching the box, with their nodes and turn restrictions."""
    w, s, e, n = box
    ways, relations = set(), set()
    # Tag filters run in C++, so Python only sees the few objects that matter.
    roads = (osmium.FileProcessor(src, osmium.osm.NODE | osmium.osm.WAY).with_locations()
             .with_filter(osmium.filter.EntityFilter(osmium.osm.WAY))
             .with_filter(osmium.filter.KeyFilter("highway")))
    for way in roads:
        if any(nd.location.valid() and w <= nd.lon <= e and s <= nd.lat <= n for nd in way.nodes):
            ways.add(way.id)
    for rel in (osmium.FileProcessor(src, osmium.osm.RELATION)
                .with_filter(osmium.filter.KeyFilter("restriction", "restriction:motorcycle"))):
        members = [m.ref for m in rel.members if m.type == "w"]
        if members and all(m in ways for m in members):
            relations.add(rel.id)
    print(f"{len(ways)} roads, {len(relations)} turn restrictions")
    with osmium.BackReferenceWriter(str(dst), ref_src=str(src), overwrite=True,
                                    remove_tags=False) as out:
        for obj in osmium.FileProcessor(src, osmium.osm.WAY | osmium.osm.RELATION).with_filter(
                osmium.filter.KeyFilter("highway", "restriction", "restriction:motorcycle")):
            if obj.id in (ways if obj.is_way() else relations):
                out.add(obj)


def write_country(dst, box):
    """A one-rectangle 'India', so Valhalla knows traffic keeps left there.

    The real border is not in a regional extract, and without a country Valhalla
    assumes right-hand traffic. Only valid for regions entirely inside India.
    """
    w, s, e, n = box[0] - 1, box[1] - 1, box[2] + 1, box[3] + 1
    from osmium.osm.mutable import Node, Relation, Way
    with osmium.SimpleWriter(str(dst), overwrite=True) as out:
        for i, loc in enumerate(((w, s), (e, s), (e, n), (w, n)), 1):
            out.add_node(Node(id=i, location=loc, version=1))
        out.add_way(Way(id=1, nodes=[1, 2, 3, 4, 1], version=1,
                        tags={"boundary": "administrative", "admin_level": "2"}))
        out.add_relation(Relation(id=1, version=1, members=[("w", 1, "outer")], tags={
            "type": "boundary", "boundary": "administrative", "admin_level": "2",
            "name": "India", "name:en": "India", "ISO3166-1": "IN", "ISO3166-1:alpha2": "IN"}))


def run(*cmd):
    # Called directly: the pyvalhalla wrapper needs an activated virtual environment.
    tool = valhalla.PYVALHALLA_DIR / "bin" / cmd[0]
    prefix = [tool] if tool.exists() else [sys.executable, "-m", f"valhalla.{cmd[0]}"]
    done = subprocess.run([*map(str, prefix), *map(str, cmd[1:])],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if done.returncode:
        sys.exit(f"{cmd[0]} failed:\n" + "\n".join(done.stdout.splitlines()[-20:]))


def main(src, name, bbox):
    box = tuple(map(float, bbox.split(",")))
    out = MAPS / f"{name}-routing"
    out.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    with tempfile.TemporaryDirectory(dir=MAPS) as tmp:
        tmp = Path(tmp)
        country = tmp / "country.osm.pbf"
        # Cutting a 560 MB file takes minutes, so keep the result for later rebuilds.
        key = f"{Path(src).stat().st_mtime_ns}-{bbox}".replace(",", "_")
        roads = MAPS / f"{name}-roads-{key}.osm.pbf"
        if not roads.exists():
            cut_roads(src, tmp / "roads.osm.pbf", box)
            (tmp / "roads.osm.pbf").replace(roads)
        write_country(country, box)
        (tmp / "tiles").mkdir()
        cfg = valhalla.get_config(tile_extract="", tile_dir=tmp / "tiles")
        cfg["mjolnir"]["tile_extract"] = str(tmp / "tiles.tar")
        cfg["mjolnir"]["admin"] = str(tmp / "admin.sqlite")
        cfg["mjolnir"]["timezone"] = ""
        conf = tmp / "build.json"
        conf.write_text(json.dumps(cfg))
        run("valhalla_build_admins", "-c", conf, country)
        run("valhalla_build_tiles", "-c", conf, roads)
        run("valhalla_build_extract", "-c", conf, "--overwrite")
        # Replace the old data only once the new build is complete.
        (tmp / "tiles.tar").replace(out / "tiles.tar")
    size = (out / "tiles.tar").stat().st_size / 1e6
    print(f"{out}: {size:.0f} MB in {time.monotonic() - start:.0f} s")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
