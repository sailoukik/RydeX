#!/usr/bin/env python3
"""Writes the factory's part list and placement file: factory_files.py ORDER.json CATALOGUE.json OUT_DIR

Lays JLCPCB's footprint over ours, pad by pad, to find the turn and shift between the two. Stops if a part does not fit.
"""
import collections
import csv
import json
import math
import re
import sys
from pathlib import Path

NUMBERS = json.load(open(Path(__file__).with_name("order_parts.json")))
# Pads JLCPCB numbers differently: {theirs: ours}. Its LED has 1 = anode, its buttons number all four legs
RENAME = {"CHG": {"1": "2", "2": "1"}, "RESET": {"1": "1", "2": "1", "3": "2", "4": "2"}}
RENAME["BOOT"] = RENAME["RESET"]
# easyeda.com refused these, but the turn is still clear
NO_TURN = {"C72523": "plus on the left, like C14", "C77343": "same drawing family as D6", "C5349680": "coil, works either way round"}
# Direction to confirm by eye in JLCPCB's placement preview
LOOK = {"J1": "slots in the plastic face the board edge", "J4": "like J1", "J3": "like J1", "J10": "single signal pad towards the left", "U18": "dot at bottom left"}


def order_number(p):
    size = re.search(r"_(\d{4})_\d{4}Metric", p["footprint"])
    return p["lcsc"] or NUMBERS[f"{p['value']}|{size[1] if size else ''}"]


def needs_shape(p):
    """Parts from rydex.pretty were drawn by JLCPCB, and plain two-pad parts work either way round. The rest need comparing."""
    return not p["footprint"].startswith("rydex:") and not re.search(r":[RCL]_\d{4}_", p["footprint"])


def turn(x, y, degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return x * c + y * s, y * c - x * s


def fit(part, theirs):
    """Best (worst pad distance in mm, turn, shift) that puts their footprint on ours."""
    names = RENAME.get(part["value"], {})
    ours = collections.defaultdict(list)
    for n, x, y, *_ in part["pads"]:
        ours[n].append((x, y))
    best = None
    for r in (0, 90, 180, 270):
        pairs, missing = [], 0
        for n, x, y, *_ in theirs:
            n = names.get(n, n)
            if n in ours:
                pairs.append((*turn(x, y, r), ours[n]))
            else:
                missing += 1
        if not pairs:
            return None
        single = [p for p in pairs if len(p[2]) == 1]
        if single:
            dx = sum(p[2][0][0] - p[0] for p in single) / len(single)
            dy = sum(p[2][0][1] - p[1] for p in single) / len(single)
        else:  # every number is shared by several pads: line up the middles
            every = [q for v in ours.values() for q in v]
            dx = sum(q[0] for q in every) / len(every) - sum(p[0] for p in pairs) / len(pairs)
            dy = sum(q[1] for q in every) / len(every) - sum(p[1] for p in pairs) / len(pairs)
        worst = max(min(math.hypot(a - x - dx, b - y - dy) for a, b in near) for x, y, near in pairs)
        if best is None or worst < best[0] - 0.01:
            best = (worst, r, dx, dy, missing, len(set(ours) - {names.get(t[0], t[0]) for t in theirs}))
    return best


def write_prices(groups, catalogue, out):
    rows, total = [], 0
    for code, ps in groups.items():
        c = catalogue[code]
        kind = "basic" if c["is_basic"] else "preferred" if c["is_preferred"] else "extended"
        cost = c["price"] * len(ps)
        total += cost
        refs = " ".join(p["ref"] for p in ps)
        rows.append((cost, f"| {refs} | {ps[0]['value']} | `{c['mfr']}` | [{code}](https://jlcpcb.com/partdetail/{code}) | {len(ps)} | {c['price']:.4f} | {cost:.2f} | {c['stock']:,} | {kind} |"))
    low = [f"`{catalogue[k]['mfr']}` ({catalogue[k]['stock']})" for k, ps in groups.items() if catalogue[k]["stock"] < 1000 * len(ps) and catalogue[k]["stock"] < 2000]
    basic = sum(bool(catalogue[k]["is_basic"]) for k in groups)
    top = sorted(rows, reverse=True)
    lines = [f"# Parts on the board: ${total:.2f} per board", "",
             "Written by `tools/factory_files.py` from JLCPCB's small-quantity prices. Prices and stock change daily, and JLCPCB often adds a few spares of small parts.", "",
             f"* {sum(len(p) for p in groups.values())} parts of {len(groups)} kinds: {basic} basic, {len(groups) - basic} others.",
             f"* The five dearest parts make up ${sum(r[0] for r in top[:5]):.2f}.",
             f"* **Lowest stock, order soon:** {', '.join(low)}.", "",
             "| Ref | Value | Maker's number | Order number | Per board | Each $ | Per board $ | Stock | Class |", "| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |"]
    (out / "prices.md").write_text("\n".join(lines + [r[1] for r in top]) + "\n")
    print(f"${total:.2f} per board, {basic} basic kinds of {len(groups)}, lowest stock: {low}")


def main():
    parts, catalogue, out = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), Path(sys.argv[3])
    groups, places, problems, unchecked, seen = collections.defaultdict(list), [], [], [], set()
    for p in sorted(parts, key=lambda p: (re.sub(r"\d", "", p["ref"]), int(re.sub(r"\D", "", p["ref"])))):
        code = order_number(p)
        c = catalogue[code]
        groups[code].append(p)
        f = fit(p, c["pads"]) if needs_shape(p) and c.get("pads") else None
        worst, r, dx, dy, extra, lacking = f or (0, 0, 0, 0, 0, 0)
        x, y = turn(dx, dy, p["angle"])
        places.append([p["ref"], f"{p['x'] + x:.4f}mm", f"{-p['y'] - y:.4f}mm", "Bottom" if p["back"] else "Top", f"{(p['angle'] + r) % 360:g}"])
        if code not in seen:
            seen.add(code)
            if not f and needs_shape(p) and code not in NO_TURN:
                print(f"{p['ref']:4} {c['mfr']:24} NOT CHECKED, no JLCPCB footprint")
                unchecked.append(p["ref"])
            elif f and worst > 0.1 or r or math.hypot(dx, dy) > 0.05 or extra or lacking:
                print(f"{p['ref']:4} {c['mfr']:24} turn {r:3}  shift {dx:5.2f} {dy:5.2f}  worst pad {worst:.2f} mm  pads only theirs {extra}, only ours {lacking}")
            if f and worst > 0.45:
                problems.append(p["ref"])
    with open(out / "parts.csv", "w", newline="") as file:
        w = csv.writer(file)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for code, ps in groups.items():
            w.writerow([catalogue[code]["mfr"], ",".join(p["ref"] for p in ps), ps[0]["footprint"].split(":")[1], code])
    with open(out / "placement.csv", "w", newline="") as file:
        csv.writer(file).writerows([["Designator", "Mid X", "Mid Y", "Layer", "Rotation"], *places])
    write_prices(groups, catalogue, out)
    print("Look at these in JLCPCB's preview:", "; ".join(f"{k}: {v}" for k, v in LOOK.items()))
    print(len(parts), "parts,", len(groups), "kinds. Do not fit:", problems or "none", " Not checked:", unchecked or "none")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
