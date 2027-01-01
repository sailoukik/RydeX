#!/usr/bin/env python3
"""Fetches stock and price for each ordered part, and JLCPCB's own footprint where the turn matters: fetch_catalogue.py ORDER.json CATALOGUE.json

Sends part numbers only. Sources: jlcsearch.tscircuit.com (JLCPCB stock and prices) and easyeda.com (footprints).
easyeda.com blocks fast callers, so footprints come slowly, one by one, and are kept in the catalogue for the next run.
"""
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from factory_files import needs_shape, order_number


def get(url):
    r = subprocess.run(["curl", "-sS", "-m", "25", url], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {}


def stock(code):
    for _ in range(4):
        found = get(f"https://jlcsearch.tscircuit.com/api/search?q={code}&limit=5&full=true").get("components", [])
        if found:
            break
        time.sleep(2)
    return code, next((c for c in found if f"C{c['lcsc']}" == code), {})


def shape(code):
    reply = get(f"https://easyeda.com/api/products/{code}/components?version=6.4.19.5")
    drawing = reply.get("result") or {}
    package = drawing.get("packageDetail")
    if not package:
        return reply and {"shape": "none"}
    pads, pins = [], {}
    for s in (drawing.get("dataStr") or {}).get("shape", []):
        if s.startswith("P~"):
            f = [v.split("~") for v in s.split("^^")]
            pins[f[4][4]] = f[3][4]
    x, y = (float(package["dataStr"]["head"][k]) for k in "xy")
    for s in package["dataStr"]["shape"]:
        if s.startswith("PAD~"):
            f = s.split("~")
            pads.append([f[8], (float(f[2]) - x) * 0.254, (float(f[3]) - y) * 0.254])
    return {"pads": pads, "pins": pins, "shape": package["title"]}


path = Path(sys.argv[2])
old = json.load(open(path)) if path.exists() else {}
parts = json.load(open(sys.argv[1]))
codes = sorted({order_number(p) for p in parts})
with ThreadPoolExecutor(4) as pool:
    catalogue = dict(pool.map(stock, codes))
for code in codes:
    for k in ("pads", "pins", "shape"):
        if old.get(code, {}).get(k):
            catalogue[code][k] = old[code][k]
for code in sorted({order_number(p) for p in parts if needs_shape(p)}):
    if not catalogue[code].get("shape"):
        found = shape(code)
        if not found:
            print("easyeda.com refused", code, "and was not asked for more. Try again later.")
            break
        catalogue[code].update(found)
        time.sleep(3)
json.dump(catalogue, open(path, "w"))
print(len(codes), "parts. Not in JLCPCB's list:", [c for c in codes if "mfr" not in catalogue[c]] or "none")
