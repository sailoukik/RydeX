#!/usr/bin/env python3
"""Finds places for the small parts around the chosen ones in board_plan.py.

    tools/place_board.py FOOTPRINTS.json OUT.json

FOOTPRINTS.json holds each part's nets and footprint pads, written by export_footprints.py.
"""
import json
import math
import sys

import numpy as np

from board_plan import CONVERTER_SUPPLY, FIXED, H, KEEP_CLEAR, NEXT_TO, SLOT, W
from gen_sheets import GLOBAL, SHEETS

GAP, EDGE, GRID = 0.2, 0.5, 0.25
SHARE = 15  # extra mm charged for a second capacitor at the same pin
RAILS = {"GND"}
EDGE_OK = {"J1", "J2", "J3", "J4", "J5", "J6", "J7", "U11", "U16", "SW1", "SW2"}

data = json.load(open(sys.argv[1]))
block_of, order = {}, []
for s in SHEETS:
    for i, (_, big, small) in enumerate(s["blocks"]):
        for p in big + small:
            block_of[p[0]] = (s["key"], i)
            order.append(p[0])


def turn(x, y, a):  # KiCad: positive is counter-clockwise, y points down
    return {0: (x, y), 90: (y, -x), 180: (-x, -y), 270: (-y, x)}[a]


def geometry(ref, x, y, a):
    d = data[ref]
    (x1, y1), (x2, y2) = turn(d["box"][0], d["box"][1], a), turn(d["box"][2], d["box"][3], a)
    box = (x + min(x1, x2), y + min(y1, y2), x + max(x1, x2), y + max(y1, y2))
    pads = [(n, x + turn(px, py, a)[0], y + turn(px, py, a)[1]) for n, px, py in d["pads"]]
    return box, pads


def hit(a, b, gap=GAP):
    return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap


placed = {}
for ref, pos in FIXED.items():
    placed[ref] = (pos, *geometry(ref, *pos))
problems = []
refs = list(placed)
for i, a in enumerate(refs):
    b1 = placed[a][1]
    if a not in EDGE_OK and (b1[0] < 0 or b1[1] < 0 or b1[2] > W or b1[3] > H):
        problems.append(f"{a} leaves the board")
    if hit(b1, SLOT, 0.3):
        problems.append(f"{a} on the slot")
    problems += [f"{a} touches {b}" for b in refs[i + 1:] if hit(b1, placed[b][1], 0)]
if problems:
    print("\n".join(problems))

SUPPLIES = block_of["C63"]
used = {}  # (ref, pad) already has its own capacitor


def targets(ref):
    """Pads this part should sit next to: same block first, then the rest of the board."""
    want = []
    nets = [n for n in data[ref]["nets"].values() if n and n not in RAILS]
    for net in dict.fromkeys(nets):
        found = [(r, n, px, py) for r, (_, _, pads) in placed.items() for n, px, py in pads
                 if data[r]["nets"].get(n) == net]
        near = [f for f in found if block_of[f[0]] == block_of[ref]]
        if net in GLOBAL and not near:
            near = [f for f in found] if len(nets) > 1 else []
        found = near or found
        if block_of[ref] == SUPPLIES:  # one capacitor at each supply pin of the converter
            found = [(r, n, px, py) for r, (_, _, pads) in placed.items() for n, px, py in pads
                     if r == "U18" and n in CONVERTER_SUPPLY and data[r]["nets"].get(n) == net] or found
        if found:
            want.append((net, found))
    return want


def search(ref, want, cap, window, step):
    """Scores every free position in the window by distance to the wanted pads."""
    x1, x2, y1, y2 = window
    best = None
    for a in (0, 90, 180, 270):
        b, pads = geometry(ref, 0, 0, a)
        x, y = np.meshgrid(np.arange(max(math.ceil((EDGE - b[0]) / GRID) * GRID, x1), min(W - EDGE - b[2], x2), step),
                           np.arange(max(math.ceil((EDGE - b[1]) / GRID) * GRID, y1), min(H - EDGE - b[3], y2), step))
        if not x.size:
            continue
        score = np.hypot(x - W / 2, y - H / 2) * 1e-4
        for net, found in want:
            mine = [(px, py) for n, px, py in pads if data[ref]["nets"].get(n) == net]
            nearest = np.full(x.shape, np.inf)
            for r, n, fx, fy in found:
                extra = (SHARE * used.get((r, n), 0) + (0 if r[0] == "U" else 2)) if cap else 0
                for px, py in mine:
                    nearest = np.minimum(nearest, np.hypot(fx - x - px, fy - y - py) + extra)
            score += nearest * (2.5 if cap else 0.5 if net in GLOBAL and ref not in NEXT_TO else 1)
        for o in [o for _, o, _ in placed.values()] + [SLOT, *KEEP_CLEAR]:
            score[(x + b[0] < o[2] + GAP) & (x + b[2] > o[0] - GAP) & (y + b[1] < o[3] + GAP) & (y + b[3] > o[1] - GAP)] = np.inf
        k = np.unravel_index(score.argmin(), score.shape)
        if score[k] < (best[0] if best else np.inf):
            best = float(score[k]), (float(x[k]), float(y[k]), a)
    return best


def place(ref):
    """Takes the free position closest to the wanted pads: 1 mm steps first, then fine steps around the winner."""
    want = targets(ref)
    if ref in NEXT_TO:
        want = [(n, [f for f in fs if f[0] == NEXT_TO[ref]]) for n, fs in want]
        want = [w for w in want if w[1]]
    cap = ref[0] == "C"
    best = search(ref, want, cap, (0, W, 0, H), 1.0)
    if best:
        x, y, _ = best[1]
        best = search(ref, want, cap, (x - 1.5, x + 1.5, y - 1.5, y + 1.5), GRID) or best
    else:
        best = search(ref, want, cap, (0, W, 0, H), GRID)
    if best is None:
        problems.append(f"{ref} has no room")
        return
    placed[ref] = (best[1], *geometry(ref, *best[1]))
    if cap and want:
        net, found = want[0]
        mine = next((x, y) for n, x, y in placed[ref][2] if data[ref]["nets"].get(n) == net)
        r, n, *_ = min(found, key=lambda f: math.hypot(f[2] - mine[0], f[3] - mine[1]) + SHARE * used.get(f[:2], 0))
        used[(r, n)] = used.get((r, n), 0) + 1


def area_of(ref):
    b = data[ref]["box"]
    return (b[2] - b[0]) * (b[3] - b[1])


# Small capacitors go closest to their chip, then the larger ones, then the rest from the chip outwards.
todo = [r for r in order if r not in placed]
caps = sorted((r for r in todo if r[0] == "C"), key=lambda r: (area_of(r), order.index(r)))
SWITCHING = ["C20", "C22", "C30", "C39", "D5", "C40", "C6", "C5", "C7", "C8", "C9", "C10", "C12", "C13", "L5", "R70"]
rest = [r for r in todo if r[0] != "C"]
queue = [r for r in SWITCHING if r in todo] + [r for r in caps if r not in SWITCHING] + [r for r in rest if r not in SWITCHING]
while queue:
    ready = next((r for r in queue if any(len(f) for _, f in targets(r))), queue[0])
    queue.remove(ready)
    place(ready)

json.dump({r: p for r, (p, _, _) in placed.items()}, open(sys.argv[2], "w"), indent=0)
far = []
for ref in order:
    if ref in FIXED or ref not in placed:
        continue
    for net, found in targets(ref):
        mine = [(x, y) for n, x, y in placed[ref][2] if data[ref]["nets"].get(n) == net]
        d = min((math.hypot(f[2] - x, f[3] - y) for f in found if f[0] != ref for x, y in mine), default=0)
        if d > 8:
            far.append(f"{ref} {net} {d:.0f} mm")
print("far from their net:", ", ".join(far) or "none")
print("\n".join(problems) or "no overlaps", f"\n{len(placed)} of {len(order)} parts placed")
sys.exit(bool(problems))
