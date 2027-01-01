#!/usr/bin/env python3
"""Finds holes drilled into solder pads, which would draw the solder away: check_pads.py COPPER.json

Allowed: heat pads under chips and the large pads of big parts (over 2.5 square mm), where there is solder to spare.
"""
import json
import sys

HEAT = {"U1.9", "U4.17", "U6.9"}
data = json.load(open(sys.argv[1]))
found = {}
for net, d in data.items():
    for name, layer, _, shape, through in d["pads"]:
        if layer != "F" or through or not shape or name in HEAT:
            continue
        xs, ys = ([q[i] for outer, _ in shape for q in outer] for i in (0, 1))
        x1, x2, y1, y2 = min(xs), max(xs), min(ys), max(ys)
        if (x2 - x1) * (y2 - y1) > 2.5:
            continue
        for x, y, drill in d["vias"]:
            if x1 - drill / 2 < x < x2 + drill / 2 and y1 - drill / 2 < y < y2 + drill / 2:
                found[name] = (round(x, 2), round(y, 2))
print(len(found), "small pads with a hole in them", *(f"{k} {v}" for k, v in sorted(found.items())))
sys.exit(bool(found))
