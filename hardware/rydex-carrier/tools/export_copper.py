"""Writes all copper of the finished board for check_drop.py. Run with KiCad's Python: export_copper.py BOARD.kicad_pcb OUT.json"""
import json
import sys

import pcbnew

board = pcbnew.LoadBoard(sys.argv[1])
LAYERS = {"F": pcbnew.F_Cu, "IN1": pcbnew.In1_Cu, "IN2": pcbnew.In2_Cu, "B": pcbnew.B_Cu}


def xy(p):
    return [pcbnew.ToMM(p.x) - 50, pcbnew.ToMM(p.y) - 50]


def rings(shape):
    return [[[xy(shape.Outline(i).CPoint(k)) for k in range(shape.Outline(i).PointCount())],
             [[xy(shape.Hole(i, h).CPoint(k)) for k in range(shape.Hole(i, h).PointCount())] for h in range(shape.HoleCount(i))]]
            for i in range(shape.OutlineCount())]


out = {}
for t in board.GetTracks():
    n = out.setdefault(t.GetNetname().split("/")[-1], {"tracks": [], "vias": [], "pads": [], "areas": []})
    if t.Type() == pcbnew.PCB_VIA_T:
        n["vias"].append([*xy(t.GetPosition()), pcbnew.ToMM(t.GetDrill())])
    else:
        n["tracks"].append([next(k for k, v in LAYERS.items() if v == t.GetLayer()), *xy(t.GetStart()), *xy(t.GetEnd()), pcbnew.ToMM(t.GetWidth())])
for fp in board.Footprints():
    for p in fp.Pads():
        n = out.setdefault(p.GetNetname().split("/")[-1], {"tracks": [], "vias": [], "pads": [], "areas": []})
        for k, v in LAYERS.items():
            if p.IsOnLayer(v):
                s = pcbnew.SHAPE_POLY_SET()
                p.TransformShapeToPolygon(s, v, 0, 5000, pcbnew.ERROR_INSIDE)
                n["pads"].append([f"{fp.GetReference()}.{p.GetNumber()}", k, xy(p.GetPosition()), rings(s), p.HasHole()])
for z in board.Zones():
    if not z.GetIsRuleArea():
        k = next(k for k, v in LAYERS.items() if v == z.GetFirstLayer())
        out[z.GetNetname().split("/")[-1]]["areas"].append([k, rings(z.GetFilledPolysList(z.GetFirstLayer()))])
json.dump(out, open(sys.argv[2], "w"))
