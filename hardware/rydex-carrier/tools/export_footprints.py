"""Writes nets, pads and size of every part for place_board.py. Run with KiCad's Python: PARTS.json OUT.json KICAD_FOOTPRINTS"""
import json
import sys
from pathlib import Path

import pcbnew

mm = pcbnew.ToMM
own = str(Path(__file__).resolve().parent.parent / "elec/lib/rydex.pretty")
cache, out = {}, {}
for ref, value, fp, nets, *_ in json.load(open(sys.argv[1])):
    if fp not in cache:
        lib, name = fp.split(":")
        f = pcbnew.FootprintLoad(own if lib == "rydex" else f"{sys.argv[3]}/{lib}.pretty", name)
        pads = [(p.GetNumber(), mm(p.GetPosition().x), mm(p.GetPosition().y)) for p in f.Pads()]
        boxes = [p.GetBoundingBox() for p in f.Pads()]
        crt = f.GetCourtyard(pcbnew.F_CrtYd).BBox()
        boxes += [crt] if crt.GetWidth() else []
        # bodies drawn only on the silkscreen count too, except for tiny pin 1 marks
        g = [i.GetBoundingBox() for i in f.GraphicalItems() if i.GetLayer() == pcbnew.F_SilkS and i.GetClass() != "PCB_TEXT"
             and max(i.GetBoundingBox().GetWidth(), i.GetBoundingBox().GetHeight()) > pcbnew.FromMM(1)]
        boxes += g if lib == "rydex" else []
        cache[fp] = dict(pads=pads, box=[mm(min(b.GetLeft() for b in boxes)), mm(min(b.GetTop() for b in boxes)),
                                         mm(max(b.GetRight() for b in boxes)), mm(max(b.GetBottom() for b in boxes))])
    out[ref] = dict(cache[fp], nets=nets, value=value, footprint=fp)
json.dump(out, open(sys.argv[2], "w"))
