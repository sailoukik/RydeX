#!/usr/bin/env python3
"""Draws the housing from the STL files made by check_fit.sh: draw_housing.py STL_FOLDER OUT.png"""
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

folder, out = sys.argv[1:]
COLOUR = {"rear": (88, 92, 98), "front": (150, 156, 162), "retainer": (214, 180, 130), "stand_board": (60, 150, 80),
          "stand_radxa": (150, 110, 210), "stand_loose": (240, 160, 50), "stand_screen": (40, 44, 60), "stand_cable": (190, 130, 40)}
mesh = {n: np.array([float(x) for m in re.findall(r"vertex (\S+) (\S+) (\S+)", open(f"{folder}/{n}.stl").read()) for x in m]).reshape(-1, 3, 3) for n in COLOUR}


def view(parts, yaw, pitch, size):
    """parts: (name, z shift). Returns a z-buffered picture, seen from the front after turning by yaw and tilting by pitch."""
    w, h = size
    a, b = np.radians((yaw, pitch))
    turn = np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]]) @ np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    sets = [(n, (mesh[n] + (0, 0, dz)) @ turn.T) for n, dz in parts]
    pts = np.concatenate([t.reshape(-1, 3) for _, t in sets])
    lo, hi = pts.min(0), pts.max(0)
    s = min((w - 20) / (hi[0] - lo[0]), (h - 20) / (hi[1] - lo[1]))
    mid = (lo + hi) / 2
    image, depth = np.full((h, w, 3), 255, np.uint8), np.full((h, w), -1e9)
    for name, tris in sets:
        normal = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        normal /= np.linalg.norm(normal, axis=1, keepdims=True) + 1e-12
        light = 0.45 + 0.55 * np.clip(normal @ (np.array([-0.35, 0.55, 0.75])), 0, 1)
        x, y = (tris[..., 0] - mid[0]) * s + w / 2, (mid[1] - tris[..., 1]) * s + h / 2
        for i in np.flatnonzero(normal[:, 2] > 1e-3):
            x1, x2 = int(max(x[i].min(), 0)), int(min(x[i].max() + 2, w))
            y1, y2 = int(max(y[i].min(), 0)), int(min(y[i].max() + 2, h))
            gx, gy = np.meshgrid(np.arange(x1, x2), np.arange(y1, y2))
            (ax, bx, cx), (ay, by, cy) = x[i], y[i]
            area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
            if abs(area) < 1e-9:
                continue
            u = ((gx - ax) * (cy - ay) - (cx - ax) * (gy - ay)) / area
            v = ((bx - ax) * (gy - ay) - (gx - ax) * (by - ay)) / area
            z = tris[i, 0, 2] + u * (tris[i, 1, 2] - tris[i, 0, 2]) + v * (tris[i, 2, 2] - tris[i, 0, 2])
            hit = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (z > depth[y1:y2, x1:x2])
            depth[y1:y2, x1:x2][hit] = z[hit]
            image[y1:y2, x1:x2][hit] = np.array(COLOUR[name]) * light[i]
    return Image.fromarray(image)


inside = [("stand_board", 0), ("stand_radxa", 0), ("stand_loose", 0)]
sheet = Image.new("RGB", (1700, 1500), "white")
d = ImageDraw.Draw(sheet)
for (x, y), size, title, args in (
        ((10, 50), (830, 600), "Rider's side", ([("front", 0), ("rear", 0), ("stand_screen", 0)], -28, 18)),
        ((860, 50), (830, 600), "Back, with the mount and cable exits", ([("front", 0), ("rear", 0)], 150, 18)),
        ((10, 720), (830, 760), "Inside, seen from the back with the shell off", ([("front", 0), ("retainer", 0), ("stand_screen", 0), *inside], 180, 0)),
        ((860, 720), (830, 760), "Order of the layers", ([("rear", 0), *((n, 60) for n, _ in inside), ("retainer", 110), ("stand_cable", 150), ("stand_screen", 155), ("front", 200)], -62, 22))):
    sheet.paste(view(*args, size), (x, y))
    d.text((x + 10, y - 38), title, font=ImageFont.load_default(28), fill="black")
sheet.save(out)
