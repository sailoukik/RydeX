#!/usr/bin/env python3
"""Writes every part's position and pads from the board, run with KiCad's python: export_parts.py BOARD.kicad_pcb PARTS.json"""
import json
import sys

import pcbnew

mm = pcbnew.ToMM
board = pcbnew.LoadBoard(sys.argv[1])
out = []
for fp in board.Footprints():
    if fp.IsExcludedFromBOM():
        continue
    x, y, angle = mm(fp.GetPosition().x), mm(fp.GetPosition().y), fp.GetOrientationDegrees()
    fp.SetOrientationDegrees(0)
    pads = []
    for p in fp.Pads():
        b = p.GetBoundingBox()
        pads.append([p.GetNumber(), mm(b.GetCenter().x) - x, mm(b.GetCenter().y) - y, mm(b.GetWidth()), mm(b.GetHeight()), mm(p.GetDrillSize().x), p.GetNetname()])
    out.append(dict(ref=fp.GetReference(), value=fp.GetValue(), footprint=str(fp.GetFPID().GetUniStringLibId()), lcsc=fp.GetFieldText("LCSC"),
                    x=x, y=y, angle=angle, back=fp.IsFlipped(), smd=bool(fp.GetAttributes() & pcbnew.FP_SMD), pads=pads))
json.dump(out, open(sys.argv[2], "w"))
print(len(out), "parts")
