"""Takes in the auto-router's result and adds the copper areas. Run with KiCad's Python:

    route_finish.py BOARD.kicad_pcb ROUTED.ses

Power nets get wide copper on top of their tracks, ground fills the rest of every layer, and ground holes tie the layers together.
"""
import math
import sys

import pcbnew

from board_plan import H, POURS, W
from route_prepare import B, F, IN2, X0, Y0, area, mm, rect, via

path, ses = sys.argv[1:]
board = pcbnew.LoadBoard(path)
if not pcbnew.ImportSpecctraSES(board, ses):
    sys.exit("could not read the router's result")
for t in board.GetTracks():  # the router may go thinner than the factory likes
    if t.Type() == pcbnew.PCB_TRACE_T and t.GetWidth() < mm(0.1):
        t.SetWidth(mm(0.1))
nets = {str(k).split("/")[-1]: n for k, n in board.GetNetsByName().items()}
edge = rect(0.4, 0.4, W - 0.4, H - 0.4)
for layer in (F, IN2, B):
    area(board, nets["GND"], layer, edge, 0, name="ground")
for i, (net, layer, points) in enumerate(POURS):
    area(board, nets[net], {"F": F, "B": B, "IN2": IN2}[layer], points, 10 + i, clearance=0.15, solid=True, name=f"{net} copper")

# Ground holes about every 5 mm, wherever there is room
fill = pcbnew.ZONE_FILLER(board)
fill.Fill(board.Zones())
items = [(pcbnew.ToMM(t.GetStart().x) - X0, pcbnew.ToMM(t.GetStart().y) - Y0, pcbnew.ToMM(t.GetEnd().x) - X0, pcbnew.ToMM(t.GetEnd().y) - Y0,
          pcbnew.ToMM(t.GetWidth(F) if t.Type() == pcbnew.PCB_VIA_T else t.GetWidth()) / 2) for t in board.GetTracks()]
pads = []
for fp in board.Footprints():
    for p in fp.Pads():
        b = p.GetBoundingBox()
        pads.append((pcbnew.ToMM(b.GetLeft()) - X0, pcbnew.ToMM(b.GetTop()) - Y0, pcbnew.ToMM(b.GetRight()) - X0, pcbnew.ToMM(b.GetBottom()) - Y0))
ground = [z for z in board.Zones() if not z.GetIsRuleArea() and z.GetNetname() == "GND"]


def away(x, y, s):
    dx, dy = s[2] - s[0], s[3] - s[1]
    u = max(0, min(1, ((x - s[0]) * dx + (y - s[1]) * dy) / (dx * dx + dy * dy))) if dx or dy else 0
    return math.hypot(x - s[0] - u * dx, y - s[1] - u * dy) - s[4]


def free(x, y):
    return not (any(away(x, y, s) < 0.42 for s in items)
                or any(a - 0.42 < x < c + 0.42 and b - 0.42 < y < d + 0.42 for a, b, c, d in pads))


def hole(net, x, y):
    via(board, net, x, y, lock=False)
    items.append((x, y, x, y, 0.25))


# Wide copper on the front gets several holes into the power area of the same net
inner = {z.GetNetname(): z for z in board.Zones() if not z.GetIsRuleArea() and z.GetFirstLayer() == IN2 and z.GetNetname() != "GND"}
ties = 0
for z in [z for z in board.Zones() if z.GetZoneName().endswith(" copper") and z.GetNetname() in inner]:
    b, here = z.GetBoundingBox(), 0
    x1, y1, x2, y2 = (pcbnew.ToMM(v) - o for v, o in ((b.GetLeft(), X0), (b.GetTop(), Y0), (b.GetRight(), X0), (b.GetBottom(), Y0)))
    for i in range(int((x2 - x1) / 0.9) + 1):
        for j in range(int((y2 - y1) / 0.9) + 1):
            x, y = x1 + i * 0.9, y1 + j * 0.9
            spot = pcbnew.VECTOR2I(mm(X0 + x), mm(Y0 + y))
            if here < 14 and z.HitTestFilledArea(F, spot, 0) and inner[z.GetNetname()].HitTestFilledArea(IN2, spot, 0) and free(x, y):
                hole(z.GetNet(), x, y)
                here += 1
    ties += here

placed = []
for i in range(1, int(W / 2.5)):
    for j in range(1, int(H / 2.5)):
        x, y = i * 2.5, j * 2.5
        spot = pcbnew.VECTOR2I(mm(X0 + x), mm(Y0 + y))
        if sum(z.HitTestFilledArea(z.GetFirstLayer(), spot, 0) for z in ground if z.GetFirstLayer() in (F, B)) < 2:
            continue  # only where it joins ground on both outside layers
        if not free(x, y) or (x > 94 and 24.5 < y < 39.5):  # not under the ESP32 antenna
            continue
        if any(math.hypot(x - a, y - b) < 4 for a, b in placed):
            continue
        hole(nets["GND"], x, y)
        placed.append((x, y))
fill.Fill(board.Zones())
pcbnew.SaveBoard(path, board)
print(len(placed), "ground holes and", ties, "power holes added")
