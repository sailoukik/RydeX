"""Creates the unrouted board from board_plan.py and the found positions. Run with KiCad's Python:

    build_board.py NETLIST POSITIONS.json FOOTPRINTS.json KICAD_FOOTPRINTS OUT.kicad_pcb

Overwrites OUT, so stop using it once tracks are drawn.
"""
import json
import re
import sys
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from board_plan import H, SLOT, W  # noqa: E402
from gen_sheets import PROJECT, SHEETS, block_at, uid  # noqa: E402

netlist, positions, parts, lib_dir, out = sys.argv[1:]
text, positions, parts = open(netlist).read(), json.load(open(positions)), json.load(open(parts))
X0, Y0 = 50, 50  # where the board's top left corner sits on the page
mm = pcbnew.FromMM


PRINTED = {"J1", "J3", "J4", "J8", "J9", "J10", "SW1", "SW2", "TP1", "U1", "U11", "U18", "Q1", "L1", "L2"}


def at(x, y):
    return pcbnew.VECTOR2I(mm(X0 + x), mm(Y0 + y))


board = pcbnew.CreateEmptyBoard()  # NewBoard would reset the project settings
board.SetCopperLayerCount(4)
pad_net, nets = {}, {}
for m in re.finditer(r"\(net\s+\(code", text):
    block = block_at(text, m.start())
    name = re.search(r'\(name "([^"]*)"\)', block).group(1)
    nets[name] = pcbnew.NETINFO_ITEM(board, name)
    board.Add(nets[name])
    for r, p in re.findall(r'\(node\s+\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', block):
        pad_net[r, p] = nets[name]

sheet_of, lcsc = {}, {}
for s in SHEETS:
    for _, big, small in s["blocks"]:
        for p in big + small:
            sheet_of[p[0]], lcsc[p[0]] = s["key"], p[4]
for ref, (x, y, angle) in positions.items():
    lib, name = parts[ref]["footprint"].split(":")
    fp = pcbnew.FootprintLoad(str(HERE.parent / "elec/lib/rydex.pretty") if lib == "rydex" else f"{lib_dir}/{lib}.pretty", name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetReference(ref)
    fp.SetValue(parts[ref]["value"])
    fp.SetPath(pcbnew.KIID_PATH(f"/{uid(sheet_of[ref], 'sheet')}/{uid(sheet_of[ref], 's', ref)}"))
    fp.SetPosition(at(x, y))
    fp.SetOrientationDegrees(angle)
    for pad in fp.Pads():
        if (ref, pad.GetNumber()) in pad_net:
            pad.SetNet(pad_net[ref, pad.GetNumber()])
    fp.SetField("LCSC", lcsc[ref])
    fp.GetField("LCSC").SetVisible(False)
    fp.Value().SetVisible(False)
    fp.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
    fp.Reference().SetTextThickness(mm(0.12))
    if ref not in PRINTED:  # too crowded to print, still shown on the assembly layer
        fp.Reference().SetLayer(pcbnew.F_Fab)
    board.Add(fp)


def outline(x1, y1, x2, y2, radius):
    s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_RECT)
    s.SetStart(at(x1, y1))
    s.SetEnd(at(x2, y2))
    s.SetCornerRadius(mm(radius))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(mm(0.1))
    board.Add(s)


outline(0, 0, W, H, 3)
outline(*SLOT, 1)
pcbnew.SaveBoard(out, board)
print(len(positions), "parts,", len(nets), "nets")
