"""Draws what must not be left to the auto-router, then exports the board for it. Run with KiCad's Python:

    route_prepare.py BOARD.kicad_pcb OUT.dsn

Layers: F.Cu parts and signals, In1 solid ground, In2 power areas, B.Cu signals.
Adds: HDMI pairs, heat vias, ground and power areas, and the ESP32 antenna keep-out.
"""
import math
import sys

import pcbnew

from board_plan import H, POWER_AREAS, POWER_HOLES, SLOT, W

X0, Y0 = 50, 50
mm = pcbnew.FromMM
F, B, IN1, IN2 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu
WIDTH = 0.15  # about 50 ohm on JLC04161H-3313, so 100 ohm for a pair this far apart


def at(x, y):
    return pcbnew.VECTOR2I(mm(X0 + x), mm(Y0 + y))


def line(board, net, points, layer, width=WIDTH, lock=True):
    """Adds a track through the points. Returns its length."""
    total = 0
    for a, b in zip(points, points[1:]):
        if math.dist(a, b) < 1e-6:
            continue
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(at(*a))
        t.SetEnd(at(*b))
        t.SetWidth(mm(width))
        t.SetLayer(layer)
        t.SetNet(net)
        t.SetLocked(lock)
        board.Add(t)
        total += math.dist(a, b)
    return total


def via(board, net, x, y, size=0.5, drill=0.3, lock=True):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(at(x, y))
    v.SetWidth(mm(size))
    v.SetDrill(mm(drill))
    v.SetNet(net)
    v.SetLocked(lock)
    board.Add(v)


def area(board, net, layer, points, priority=0, clearance=0.2, solid=False, name=""):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    if net:
        z.SetNet(net)
    z.Outline().NewOutline()
    for p in points:
        z.Outline().Append(at(*p))
    z.SetAssignedPriority(priority)
    z.SetLocalClearance(mm(clearance))
    z.SetMinThickness(mm(0.2))
    z.SetThermalReliefGap(mm(0.2))
    z.SetThermalReliefSpokeWidth(mm(0.3))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetZoneName(name)
    board.Add(z)
    return z


def rect(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def joined(*ys_and_xs):
    """Points for a track that runs level, with 45 degree steps: (x, y) pairs, each step starts at the given x."""
    out = [ys_and_xs[0]]
    for x, y in ys_and_xs[1:]:
        px, py = out[-1]
        out += [(x, py), (x + abs(y - py), y)]
    return out


def bumps(points, x, y, height, up):
    """Three small detours on the level stretch at y, starting at x, to add length."""
    extra = []
    for i in range(3):
        s = x + i * (2 * height + 2)
        extra += [(s, y), (s + height, y + up * height), (s + height + 1, y + up * height), (s + 2 * height + 1, y)]
    i = next(i for i, (a, b) in enumerate(zip(points, points[1:])) if a[1] == b[1] == y and a[0] <= x and b[0] >= extra[-1][0])
    return points[:i + 1] + extra + points[i + 1:]


# pair: socket x and y (N, P), ESD y (N), column x (P, N), level y after the fold (P), y at the converter (P)
PAIRS = {
    "CK": ("inner", 6.2, 4.0, (19.5, 20.0), 14.8, 17.5),
    "D0": ("outer", 6.8, 5.5, (17.5, 18.0), 13.6, 16.0),
    "D1": ("inner", 7.4, 8.8, (15.5, 16.0), 12.4, 13.5),
    "D2": ("outer", 8.0, 10.3, (None, 14.0), 11.2, 11.0),
}


def hdmi(board):
    nets = board.GetNetsByName()
    for name, (row, y0, esd, columns, level, end) in PAIRS.items():
        plans = {}
        for k, (sign, column) in enumerate((("P", columns[0]), ("N", columns[1]))):
            net = nets[f"/Display/{name}{sign}"] if f"/Display/{name}{sign}" in nets else nets[name + sign]
            p = sign == "P"
            a, e, l, z = y0 + 0.4 * p, esd + 0.5 * p, level + 0.5 * (not p), end + 0.5 * (not p)
            length = 0
            late = 0.25 if p == (e < a) else 0  # the track on the inside of the bend turns later, which keeps the gap
            if row == "inner":  # leaves under the socket, on the other side of the board, then back up at the ESD chip
                out = {"CK": (6.124, 6.524), "D1": (7.476, 7.876)}[name][p]
                hole = {"CK": (5.95, 6.65), "D1": (7.35, 8.05)}[name][p]
                up = 9.6 if p else 10.25
                length += line(board, net, [(5.27, a), (4.75, a), (4.75 - abs(out - a), out), (3 + abs(hole - out), out), (3, hole)], F)
                via(board, net, 3, hole)
                length += line(board, net, [(3, hole), (3 + abs(hole - out), out), (6.3 + late, out), (6.3 + late + abs(e - out), e), (up, e)], B)
                via(board, net, up, e)
                length += line(board, net, [(up, e), (11.12, e)], F)
            else:
                bend = {"D0": 8.3, "D2": 6.95}[name] + late  # D0 leaves room for a ground hole
                length += line(board, net, [(6.49, a), (bend, a), (bend + abs(e - a), e), (11.12, e)], F)
            length += line(board, net, [(11.12, e), (11.88, e)], F)
            if column:
                length += line(board, net, [(11.88, e), (column, e)], F)
                via(board, net, column, e)
                length += line(board, net, [(column, e), (column, l)], B)
                via(board, net, column, l)
                last = [(column, l)]
            else:
                last = [(11.88, e), (14.5, e), (14.5 + abs(l - e), l)]
            last = joined((last[-1][0], l), (31, z)) if column else last + joined((last[-1][0], l), (31, z))[1:]
            plans[sign] = (net, length, last + [(51.6, z)], z)
        size = {s: p[1] + sum(math.dist(a, b) for a, b in zip(p[2], p[2][1:])) for s, p in plans.items()}
        short = size["N"] - size["P"]
        net, _, points, z = plans["P"]
        line(board, net, bumps(points, 37, z, short / 3 / (2 * math.sqrt(2) - 2), -1), F)
        line(board, plans["N"][0], plans["N"][2], F)
        print(f"{name}: {size['N']:.1f} mm, P was {short:.2f} mm shorter and got three bumps")


def socket_ground(board):
    """The HDMI socket's ground pins, boxed in by the pairs."""
    gnd = board.GetNetsByName()["GND"]
    for points in ([(5.27, 8.2), (4.45, 8.2), (4.3, 8.36)], [(5.27, 7.0), (4.3, 7.0)], [(5.27, 5.8), (4.45, 5.8), (4.3, 5.64)],
                   [(6.49, 7.6), (7.5, 7.6), (7.6, 7.7)], [(6.49, 6.4), (7.45, 6.4), (7.6, 6.25)]):
        line(board, gnd, points, F)
        via(board, gnd, *points[-1])


def antenna(board):
    """GPS antenna line, 50 ohm, straight from the chip to the plug with L5 on the way."""
    net = next(n for k, n in board.GetNetsByName().items() if str(k).endswith("GNSS_RF"))
    line(board, net, [(87.4, 11.7), (85.9, 11.7), (85.03, 12.57), (85.03, 14.5)], F)
    line(board, net, [(85.9, 10.48), (85.9, 11.7)], F)


def heat_vias(board):
    """Holes that carry heat from the chips' metal undersides into the ground layers."""
    gnd = board.GetNetsByName()["GND"]
    for ref, number, columns, rows, pitch in (("U1", "9", 2, 3, 1.0), ("U4", "17", 2, 2, 0.9), ("U6", "9", 1, 2, 0.8)):
        pad = next(p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == number)
        x, y = pcbnew.ToMM(pad.GetPosition().x) - X0, pcbnew.ToMM(pad.GetPosition().y) - Y0
        for i in range(columns):
            for j in range(rows):
                via(board, gnd, x + (i - (columns - 1) / 2) * pitch, y + (j - (rows - 1) / 2) * pitch)


def strong_currents(board):
    """Holes and tracks for the big loads that the router would squeeze through one hole."""
    nets = {str(k).split("/")[-1]: n for k, n in board.GetNetsByName().items()}
    for net, spots in POWER_HOLES.items():
        for x, y in spots:
            via(board, nets[net], x, y)
    u6 = pad_at(board, "C26", "2")
    line(board, nets["GND"], [u6, POWER_HOLES["GND"][0]], F)
    for a, b in ((0, 1), (2, 3), (4, 5), (5, 6)):
        line(board, nets["CHG_IN"], [POWER_HOLES["CHG_IN"][a], POWER_HOLES["CHG_IN"][b]], B, 1)
        line(board, nets["CHG_IN"], [POWER_HOLES["CHG_IN"][a], POWER_HOLES["CHG_IN"][b]], F, 0.5)
    line(board, nets["CHG_IN"], [(55.8, 70.3), (55.8, 69.4), (50.3, 63.9), (50.3, 56.3)], B, 1)
    line(board, nets["CHG_IN"], [(56.7, 70.3), (56.7, 69.4), (57.6, 69.2), pad_at(board, "U3", "1")], F, 0.5)
    line(board, nets["CHG_IN"], [pad_at(board, "U3", "1"), pad_at(board, "U3", "8")], F, 0.3)
    line(board, nets["CHG_IN"], [(50.3, 55.9), pad_at(board, "C17", "1"), pad_at(board, "U4", "13")], F, 0.3)
    bridge = [pad_at(board, "U6", "1"), (36.6, 26.1), (39, 26.1)]
    line(board, nets["5V_SYS"], bridge, F, 0.4)
    line(board, nets["5V_BOOST"], [pad_at(board, "U2", "2"), pad_at(board, "C87", "1"), (64, 58.8)], F, 0.3)
    line(board, nets["5V_BOOST"], [pad_at(board, "U2", "2"), (62, 57.9), (62, 59.7)], F, 0.3)
    sys = POWER_HOLES["5V_SYS"]
    line(board, nets["5V_SYS"], [pad_at(board, "U2", "1"), (61.65, 57.2), (61.05, 58.2), pad_at(board, "C12", "1"), sys[5], sys[7]], F, 0.35)
    line(board, nets["5V_SYS"], [sys[7], sys[6], sys[4], sys[5]], F, 0.5)
    line(board, nets["5V_SYS"], [pad_at(board, "U2", "8"), sys[9], sys[8]], F, 0.25)
    bat = POWER_HOLES["VBAT"]
    line(board, nets["VBAT"], [bat[2], bat[5]], F, 0.8)
    line(board, nets["VBAT"], [pad_at(board, "L2", "1"), (33.6, 58.5)], F, 1.5)
    line(board, nets["BST_SW"], [pad_at(board, "L2", "2"), (39.5, 60.9), (39, 61.4), (36, 61.4), (35.35, 62.05), (35.35, 64.5)], F, 1)
    line(board, nets["BST_SW"], [(35.35, 64.73), pad_at(board, "U5", "2")], F, 0.5)
    line(board, nets["GND"], [pad_at(board, "U5", "1"), POWER_HOLES["GND"][1]], F, 0.25)
    out = POWER_HOLES["5V_BOOST"][-6:]
    c25 = pad_at(board, "C25", "1")
    line(board, nets["5V_BOOST"], [(38.8, 64.04), c25, pad_at(board, "C23", "1")], F, 0.45)
    line(board, nets["5V_BOOST"], [c25, (39.8, 65.5)], F, 0.6)
    line(board, nets["5V_BOOST"], [out[0], out[1], out[3], out[2], out[0]], F, 0.5)
    line(board, nets["5V_BOOST"], [pad_at(board, "U5", "6"), pad_at(board, "C22", "1"), out[4], out[5]], F, 0.25)
    # The switches' small pins, in the order that keeps them from crossing
    for chip, a, b in (("U3", "9", 2), ("U3", "12", 3), ("U2", "9", 4), ("U2", "12", 5)):
        line(board, nets["GND"], [pad_at(board, chip, a), POWER_HOLES["GND"][b]], F, 0.15)
    for net, pin, part in (("CHG_ILM", "10", "R17"), ("CHG_SS", "11", "C16")):
        (x, y), end = pad_at(board, "U3", pin), pad_at(board, part, "1")
        line(board, nets[net], [(x, y), (55.9, y), end], F)
    (x, y), end = pad_at(board, "U2", "10"), pad_at(board, "R10", "1")
    line(board, nets["MUX_ILM"], [(x, y), (end[0], y), end], F)
    line(board, nets["MUX_SS"], [pad_at(board, "U2", "11"), (60.25, 56.25), POWER_HOLES["MUX_SS"][0]], F)
    vbus = POWER_HOLES["VBUS"]
    line(board, nets["VBUS"], [pad_at(board, "J2", "B4A9"), (53.4, 71.3), vbus[1]], F, 0.4)
    line(board, nets["VBUS"], [vbus[0], vbus[1], (59.8, 71.3), (61.1, 70), vbus[2], vbus[3]], B, 0.6)
    line(board, nets["VBUS"], [vbus[3], vbus[2], pad_at(board, "C15", "1"), (58.8, 69.5), (58.4, 69.1), pad_at(board, "U3", "2")], F, 0.4)
    line(board, nets["VBAT"], [pad_at(board, "C19", "1"), (45.5, 57.35), (44.6, 57.35)], F, 0.4)
    line(board, nets["5V_MAIN"], [pad_at(board, "C7", "1"), (66.5, 56.2), (66.5, 62.9), (65.4, 64), (59.3, 64), pad_at(board, "C88", "1"), pad_at(board, "U3", "7")], F, 0.4)


def pad_at(board, ref, number):
    p = next(p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == number).GetPosition()
    return pcbnew.ToMM(p.x) - X0, pcbnew.ToMM(p.y) - Y0


def no_holes_in_pads(board, dsn):
    """A hole in a small pad draws the solder away. The router's own setting does not prevent it, so close every pad in its file."""
    shapes = []
    for fp in board.Footprints():
        for p in fp.Pads():
            b = p.GetBoundingBox()
            x1, y1, x2, y2 = (pcbnew.ToMM(v) for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom()))
            if p.HasHole() or not p.IsOnLayer(F) or (x2 - x1) * (y2 - y1) > 2.5:
                continue
            a, c, d, e = (round(v * 1000) for v in (x1 + 0.05, -y1 - 0.05, x2 - 0.05, -y2 + 0.05))  # the router adds the hole's own ring
            shapes.append(f'    (via_keepout "" (polygon F.Cu 0 {a} {c} {d} {c} {d} {e} {a} {e} {a} {c}))\n')
    text = open(dsn).read()
    i = text.index("    (via ")
    open(dsn, "w").write(text[:i] + "".join(shapes) + text[i:])
    return len(shapes)


if __name__ == "__main__":
    path, dsn = sys.argv[1:]
    board = pcbnew.LoadBoard(path)
    board.SetLayerType(IN1, pcbnew.LT_POWER)
    board.SetLayerType(IN2, pcbnew.LT_POWER)
    hdmi(board)
    socket_ground(board)
    antenna(board)
    heat_vias(board)
    strong_currents(board)
    nets = board.GetNetsByName()
    edge = rect(0.4, 0.4, W - 0.4, H - 0.4)
    area(board, nets["GND"], IN1, edge, name="ground")
    for net, points in POWER_AREAS:
        area(board, nets[net], IN2, points, 2, solid=True, name=f"{net} area")
    keep = area(board, None, F, rect(94.5, 25, W, 39), name="ESP32 antenna")
    keep.SetIsRuleArea(True)
    keep.SetLayerSet(pcbnew.LSET.AllCuMask(4))
    keep.SetDoNotAllowTracks(True)
    keep.SetDoNotAllowVias(True)
    keep.SetDoNotAllowZoneFills(True)
    keep.SetDoNotAllowPads(False)
    keep.SetDoNotAllowFootprints(False)
    # No tracks close to the board's edge or the slot
    a, b, c, d = SLOT
    for strip in ((0, 0, W, 0.4), (0, H - 0.4, W, H), (0, 0, 0.4, H), (W - 0.4, 0, W, H), (a - 0.4, b - 0.4, c + 0.4, d + 0.4)):
        z = area(board, None, F, rect(*strip), name="edge")
        z.SetIsRuleArea(True)
        z.SetLayerSet(pcbnew.LSET.AllCuMask(4))
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowZoneFills(False)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
    pcbnew.SaveBoard(path, board)
    print("router file written:", pcbnew.ExportSpecctraDSN(board, dsn))
    print(no_holes_in_pads(board, dsn), "small pads closed to holes")
