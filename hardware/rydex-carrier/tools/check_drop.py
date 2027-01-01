#!/usr/bin/env python3
"""Computes the voltage lost in the copper of each strong-current net: check_drop.py COPPER.json

Cuts each net into 0.1 mm squares on every layer and solves the currents. Needs numpy, scipy and pillow.
Fails above 75 mV, or above 1 A in one 0.3 mm hole. Outside layers 35 um, inside layers 15 um, hole walls 18 um, copper at 75 C.
"""
import json
import math
import sys

import numpy as np
import scipy.sparse as sp
from PIL import Image, ImageDraw
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve

STEP = 0.1
RHO = 1.72e-5 * 1.22  # ohm mm at 75 C
THICK = {"F": 0.035, "IN1": 0.0152, "IN2": 0.0152, "B": 0.035}
# net: [(from pads, to pads, amps)], assumed worst cases
LOADS = {
    "+12V_IN": [(["J1.1"], ["Q1.5", "Q1.6", "Q1.7", "Q1.8"], 2.0)],
    "12V_PROT": [(["Q1.1", "Q1.2", "Q1.3"], ["FB1.1"], 2.0)],
    "12V_BUCK": [(["FB1.2"], ["U1.2"], 2.0)],
    "BUCK_SW": [(["U1.8"], ["L1.1"], 3.0)],
    "5V_MAIN": [(["L1.2"], ["U2.7"], 3.0), (["L1.2"], ["U3.7"], 1.5)],
    "5V_BOOST": [(["U5.9", "U5.6"], ["U2.2"], 3.0)],
    "5V_SYS": [(["U2.1", "U2.8"], ["U6.1", "U6.2"], 2.5), (["U2.1", "U2.8"], ["U7.4"], 0.7), (["U2.1", "U2.8"], ["L4.1"], 0.35)],
    "5V_RADXA": [(["U6.7", "U6.8"], ["J9.2", "J9.4"], 2.5)],
    "VBAT": [(["J3.1"], ["L2.1"], 3.5), (["U4.2", "U4.3"], ["J3.1"], 1.0)],
    "BST_SW": [(["L2.2"], ["U5.2"], 3.5)],
    "VBUS": [(["J2.A4B9", "J2.B4A9"], ["U3.2"], 1.5)],
    "CHG_IN": [(["U3.1", "U3.8"], ["U4.13"], 1.5)],
    "+3V3": [(["L3.2"], ["U8.1"], 0.5), (["L3.2"], ["U11.3"], 0.4)],
    "3V3_SW": [(["U8.5", "U8.6"], ["FB3.1"], 0.35)],
}
data = json.load(open(sys.argv[1]))


def solve(net, loads):
    """Returns the lost voltage and the highest current density for each load."""
    d = data[net]
    layers = [k for k in THICK if any(t[0] == k for t in d["tracks"]) or any(a[0] == k for a in d["areas"]) or any(p[1] == k for p in d["pads"])]
    pts = [q for t in d["tracks"] for q in ((t[1], t[2]), (t[3], t[4]))] + [q for a in d["areas"] for r in a[1] for q in r[0]] + [p[2] for p in d["pads"]]
    x0, y0 = min(p[0] for p in pts) - 2, min(p[1] for p in pts) - 2
    w, h = (int((max(p[i] for p in pts) + 2 - o) / STEP) for i, o in ((0, x0), (1, y0)))
    masks = {}

    def px(p):
        return ((p[0] - x0) / STEP, (p[1] - y0) / STEP)

    def fill(draw, shape, v=1):
        for outer, holes in shape:
            if v and holes:
                part = Image.new("1", (w, h))
                e = ImageDraw.Draw(part)
                e.polygon([px(q) for q in outer], fill=1)
                for hole in holes:
                    e.polygon([px(q) for q in hole], fill=0)
                draw.bitmap((0, 0), part, fill=1)
            else:
                draw.polygon([px(q) for q in outer], fill=v)

    for k in layers:
        img = Image.new("1", (w, h))
        e = ImageDraw.Draw(img)
        for a in d["areas"]:
            if a[0] == k:
                fill(e, a[1])
        for t in d["tracks"]:
            if t[0] == k:
                e.line([px(t[1:3]), px(t[3:5])], fill=1, width=max(2, round(t[5] / STEP)))
        for p in d["pads"]:
            if p[1] == k:
                fill(e, p[3])
        for x, y, _ in d["vias"]:
            (a, b), r = px((x, y)), 0.25 / STEP
            e.ellipse((a - r, b - r, a + r, b + r), fill=1)
        masks[k] = np.array(img)
    m = np.stack([masks[k] for k in layers])
    g = np.array([THICK[k] / RHO for k in layers])[:, None, None]
    number = np.full(m.shape, -1)
    number[m] = np.arange(m.sum())
    links = []  # (one square, the other, conductance)
    for axis in (2, 1):
        a = np.moveaxis(number, axis, 2)
        one, two = a[:, :, :-1], a[:, :, 1:]
        ok = (one >= 0) & (two >= 0)
        links.append((one[ok], two[ok], np.broadcast_to(g, one.shape)[ok]))
    holes, where = [], []
    for x, y, drill, signal in [[*v, True] for v in d["vias"]] + [[*p[2], 1.0, False] for p in d["pads"] if p[4] and p[1] == layers[0]]:
        j, i = (int(v) for v in px((x, y)))
        on = [number[n, i, j] for n in range(len(layers)) if m[n, i, j]]
        r = 0.5 * RHO / (math.pi * drill * 0.018)  # half the board's height between neighbouring layers
        holes += [(a, b, 1 / r, signal) for a, b in zip(on, on[1:])]
        where += [(round(x, 1), round(y, 1))] * (len(on) - 1)
    if holes:
        links.append(tuple(np.array(c) for c in list(zip(*holes))[:3]))
    one, two, c = (np.concatenate([part[k] for part in links]) for k in range(3))
    size = int(m.sum())
    matrix = sp.coo_matrix((np.concatenate([-c, -c, c, c]), (np.concatenate([one, two, one, two]), np.concatenate([two, one, one, two]))), (size, size)).tocsc()
    _, island = connected_components(matrix)

    def spot(names):
        s = np.zeros(m.shape)
        for p in d["pads"]:
            if p[0] in names and p[1] in layers:
                img = Image.new("1", (w, h))
                fill(ImageDraw.Draw(img), p[3])
                s[layers.index(p[1])] += np.array(img) & m[layers.index(p[1])]
        if not s.any():
            raise SystemExit(f"{net}: pads {names} not found")
        return (s / s.sum())[m]

    results = []
    for src, dst, amps in loads:
        a, b = spot(src), spot(dst)
        here = np.flatnonzero(island == island[np.argmax(a)])
        if (a + b)[island != island[np.argmax(a)]].any():
            results.append((src, dst, amps, None, None))
            continue
        v = np.zeros(size)  # the first square is the 0 V reference
        v[here[1:]] = spsolve(matrix[here[1:]][:, here[1:]], ((a - b) * amps)[here[1:]])
        drop = (v * a).sum() - (v * b).sum()
        hottest = max(((abs(v[x] - v[y]) * c, at) for (x, y, c, signal), at in zip(holes, where) if signal), default=(0, ""))
        results.append((src, dst, amps, drop * 1000, hottest))
    return results


bad = 0
for net in sys.argv[2:] or LOADS:
    for src, dst, amps, drop, hole in solve(net, LOADS[net]):
        name = f"{net:9} {src[0]:8} to {dst[0]:6} {amps:.2f} A"
        if drop is None:
            print(name, "NOT CONNECTED")
            bad += 1
        else:
            flag = "  TOO MUCH" if drop > 75 or hole[0] > 1.005 else ""
            bad += bool(flag)
            print(f"{name}: {drop:5.1f} mV lost, {drop * amps / 1000:.2f} W, busiest hole {hole[0]:.2f} A {hole[1]}{flag}")
sys.exit(bad > 0)
