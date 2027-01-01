#!/usr/bin/env python3
"""Writes each part's value, footprint and nets for export_footprints.py: list_parts.py KICAD_SYMBOLS PARTS.json"""
import json
import sys
from pathlib import Path

import gen_sheets as g

symbols = g.Symbols(Path(sys.argv[1]))
json.dump([[ref, value, footprint or symbols.get(lib)[2], nets] for s in g.SHEETS for b in s["blocks"]
           for ref, lib, value, footprint, _, nets in b[1] + b[2]], open(sys.argv[2], "w"))
