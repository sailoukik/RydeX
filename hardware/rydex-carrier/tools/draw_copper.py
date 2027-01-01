#!/usr/bin/env python3
"""Draws the finished copper: draw_copper.py COPPER.json OUT.png [x1 y1 x2 y2] [nets to highlight...]"""
import json
import sys

from PIL import Image, ImageDraw, ImageFont

from board_plan import H, SLOT, W

data = json.load(open(sys.argv[1]))
rest = sys.argv[3:]
try:
    x1, y1, x2, y2 = (float(v) for v in rest[:4])
    marked = rest[4:]
except ValueError:
    (x1, y1, x2, y2), marked = (0, 0, W, H), rest
S = 1500 / (x2 - x1) / (1 if marked else 2)
NAMES = {"F": "Front (parts side)", "IN1": "Ground layer", "IN2": "Power layer", "B": "Back"}
STRONG = {"5V_SYS": "#e4572e", "5V_MAIN": "#f3a712", "5V_BOOST": "#a8328f", "5V_RADXA": "#d1495b", "VBAT": "#2e86ab", "+3V3": "#3bb273", "3V3_SW": "#8ac926",
          "+12V_IN": "#8d0801", "12V_PROT": "#bb3e03", "12V_BUCK": "#ca6702", "VBUS": "#5f0f40", "CHG_IN": "#277da1"}
PALETTE = ["#4059ad", "#6b9ac4", "#5c6b73", "#7768ae", "#0a9396", "#9c6644", "#386641", "#ad2831"]


def panel(layer):
    img = Image.new("RGB", (int((x2 - x1) * S), int((y2 - y1) * S)), "white")
    d = ImageDraw.Draw(img)

    def p(q):
        return ((q[0] - x1) * S, (q[1] - y1) * S)

    def colour(net, soft):
        if net == "GND":
            return "#e3e7ea" if soft else "#aab4bb"
        if marked:
            return STRONG.get(net, "#e4572e") if net in marked else "#9fb0c0"
        return STRONG.get(net) or PALETTE[sum(map(ord, net)) % len(PALETTE)]

    for net in sorted(data, key=lambda n: n != "GND"):
        for a in data[net]["areas"]:
            if a[0] == layer:
                for outer, _ in a[1]:
                    d.polygon([p(q) for q in outer], fill=colour(net, True))
    for net, n in data.items():
        for t in n["tracks"]:
            if t[0] == layer:
                w = max(1, round(t[5] * S))
                d.line([p(t[1:3]), p(t[3:5])], fill=colour(net, False), width=w)
        for pad in n["pads"]:
            if pad[1] == layer:
                for outer, _ in pad[3]:
                    d.polygon([p(q) for q in outer], fill=colour(net, False), outline="#333" if marked else None)
    for net, n in data.items():
        for x, y, drill in n["vias"]:
            (a, b), r = p((x, y)), 0.25 * S
            d.ellipse((a - r, b - r, a + r, b + r), fill=colour(net, False))
            r = drill / 2 * S
            d.ellipse((a - r, b - r, a + r, b + r), fill="white")
    if marked and layer in ("F", "B"):
        seen = set()
        for n in data.values():
            for pad in n["pads"]:
                ref = pad[0].split(".")[0]
                if ref not in seen and x1 < pad[2][0] < x2 and y1 < pad[2][1] < y2 and layer == pad[1]:
                    seen.add(ref)
                    d.text(p(pad[2]), pad[0], font=ImageFont.load_default(13), fill="black")
    d.rectangle([*p(SLOT[:2]), *p(SLOT[2:])], fill="white", outline="black", width=2)
    d.rectangle([*p((0, 0)), *p((W, H))], outline="black", width=3)
    return img


shown = ["F", "IN2", "B"] if marked else list(NAMES)
panels = [(k, panel(k)) for k in shown]
w, h = panels[0][1].size
cols = 1 if marked else 2
sheet = Image.new("RGB", (cols * (w + 20), ((len(panels) + cols - 1) // cols) * (h + 50)), "white")
d = ImageDraw.Draw(sheet)
for i, (k, img) in enumerate(panels):
    x, y = (i % cols) * (w + 20) + 10, (i // cols) * (h + 50) + 42
    sheet.paste(img, (x, y))
    d.text((x, y - 36), NAMES[k], font=ImageFont.load_default(26), fill="black")
sheet.save(sys.argv[2])
