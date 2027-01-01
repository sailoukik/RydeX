#!/usr/bin/env python3
"""Measures the fast signals on the finished board: check_signals.py COPPER.json

HDMI pairs: both wires within 0.15 mm. Screen data: all lines within 60 mm of the clock (0.4 ns of a 30 ns cycle).
Also checks that no track cuts the ground layer.
"""
import json
import math
import sys

data = json.load(open(sys.argv[1]))
length = {n: sum(math.dist(t[1:3], t[3:5]) for t in d["tracks"]) for n, d in data.items()}
bad = 0
for pair in ("CK", "D0", "D1", "D2"):
    diff = abs(length[pair + "P"] - length[pair + "N"])
    bad += diff > 0.15
    print(f"HDMI {pair}: {length[pair + 'P']:.1f} mm, wires differ by {diff:.2f} mm, {len(data[pair + 'N']['vias'])} holes" + ("  TOO MUCH" if diff > 0.15 else ""))
lcd = {n: length[n] for n in length if n.startswith("LCD_") and n not in ("LCD_DISP",)}
clock = length["TFP_CLK"] + length["LCD_PCLK"]
spread = max(abs(v - clock) for v in lcd.values() if v != length["LCD_PCLK"])
bad += spread > 60
print(f"Screen: clock {clock:.0f} mm, data {min(lcd.values()):.0f} to {max(lcd.values()):.0f} mm, furthest from the clock by {spread:.0f} mm" + ("  TOO MUCH" if spread > 60 else ""))
print(f"GPS antenna line: {length['GNSS_RF']:.1f} mm, {len(data['GNSS_RF']['vias'])} holes")
bad += len(data["GNSS_RF"]["vias"]) > 0
cut = [n for n, d in data.items() if n != "GND" and any(t[0] == "IN1" for t in d["tracks"])]
bad += bool(cut)
print("Ground layer:", f"cut by {cut}" if cut else "not cut by any track")
sys.exit(bad > 0)
