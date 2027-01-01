#!/usr/bin/env python3
"""Draws a labelled overview of the placement: draw_plan.py FOOTPRINTS.json POSITIONS.json OUT.png"""
import json
import sys

from PIL import Image, ImageDraw, ImageFont

from board_plan import H, RADXA, SLOT, W
from gen_sheets import SHEETS

parts, pos = (json.load(open(f)) for f in sys.argv[1:3])
S, LEFT, TOP = 16, 90, 90
COLOUR = {"power": "#f4c7a1", "supervisor": "#bfe3c0", "display": "#bcd3f2", "radxa": "#e0c8ee"}
NAMES = {"U1": "12V to 5V", "L1": "coil", "U2": "5V switch", "U3": "charge switch", "U4": "charger", "U5": "boost", "L2": "coil",
         "U6": "Radxa power", "U7": "3.3V", "L3": "coil", "U8": "3.3V sw", "U10": "backlight", "L4": "coil", "U11": "ESP32", "U13": "lean",
         "U14": "compass", "U15": "pressure", "U16": "light sensor", "U17": "buttons chip", "U18": "HDMI to screen", "U19": "screen ID",
         "U22": "GPS", "J1": "12V in", "J2": "USB-C", "J3": "battery", "J4": "power btn", "J5": "thumb pod", "J6": "buzzer",
         "J7": "HDMI in", "J8": "screen cable", "J9": "", "J10": "GPS ant.", "SW1": "reset", "SW2": "boot", "D1": "surge", "Q1": "reverse"}
img = Image.new("RGB", (W * S + 2 * LEFT, H * S + 2 * TOP), "white")
d = ImageDraw.Draw(img)


def font(n):
    return ImageFont.load_default(n)


def box(b):
    return [LEFT + b[0] * S, TOP + b[1] * S, LEFT + b[2] * S, TOP + b[3] * S]


def turn(x, y, a):
    return {0: (x, y), 90: (y, -x), 180: (-x, -y), 270: (-y, x)}[a]


d.rounded_rectangle(box((0, 0, W, H)), 3 * S, fill="#f7f7f2", outline="black", width=4)
late = []
for s in SHEETS:
    for _, big, small in s["blocks"]:
        for p in big + small:
            x, y, a = pos[p[0]]
            f = parts[p[0]]
            (x1, y1), (x2, y2) = turn(*f["box"][:2], a), turn(*f["box"][2:], a)
            b = box((x + min(x1, x2), y + min(y1, y2), x + max(x1, x2), y + max(y1, y2)))
            d.rectangle(b, fill=COLOUR[s["key"]], outline="#666")
            for _, px, py in f["pads"]:
                qx, qy = turn(px, py, a)
                c = box((x + qx - 0.12, y + qy - 0.12, x + qx + 0.12, y + qy + 0.12))
                d.rectangle(c, fill="#b8860b")
            late.append((p[0], b))
d.rounded_rectangle(box(SLOT), S, fill="white", outline="black", width=3)
d.rectangle(box(RADXA), outline="#7a3fa0", width=4)
for ref, b in late:
    big = ref in NAMES
    text = f"{ref}\n{NAMES[ref]}" if big and NAMES[ref] else ref
    size = 17 if big else 9
    w, h = b[2] - b[0], b[3] - b[1]
    while size > 7 and (d.multiline_textbbox((0, 0), text, font=font(size))[2] > max(w, 46 if big else 0)):
        size -= 1
    d.multiline_text(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2), text, font=font(size), fill="black", anchor="mm", align="center")
x1, y1, x2, y2 = box(SLOT)
d.text(((x1 + x2) / 2, (y1 + y2) / 2), "slot for the screen cable", font=font(18), fill="black", anchor="mm")
d.text((LEFT + 12.5 * S, TOP + 60 * S), "Radxa Zero 3W\n(sits above,\n11 mm up)", font=font(24), fill="#7a3fa0", anchor="mm", align="center")
d.text((LEFT, 30), f"RydeX carrier board, {W} x {H} mm, seen from the back of the unit", font=font(28), fill="black")
x = LEFT
for key, name in (("power", "Power"), ("supervisor", "ESP32 and sensors"), ("display", "Screen"), ("radxa", "Radxa and GPS")):
    d.rectangle((x, H * S + TOP + 30, x + 30, H * S + TOP + 60), fill=COLOUR[key], outline="#666")
    d.text((x + 40, H * S + TOP + 33), name, font=font(22), fill="black")
    x += 330
img.save(sys.argv[3])
