#!/usr/bin/env python3
"""Draws the schematic sheets from the connection lists in *_sheet.py.

    tools/gen_sheets.py KICAD_SYMBOL_DIR

Overwrites the sheets, so stop using it once one is edited by hand.
check_netlist.py compares KiCad's own netlist with these lists.
"""
import re
import sys
import uuid
from pathlib import Path

import display_sheet
import power_sheet
import radxa_sheet
import supervisor_sheet

HERE = Path(__file__).resolve().parent.parent
OUT = HERE / "elec/layout/default"
LIB = HERE / "elec/lib/rydex.kicad_sym"
PROJECT = "rydex-carrier"

# Nets shared between sheets. Everything else stays local to its sheet.
GLOBAL = {"GND", "5V_SYS", "5V_RADXA", "+3V3", "3V3_SW", "3V0_BCKP", "RADXA_5V_EN", "BOOST_EN", "PWR_BTN",
          "VBAT_ADC", "IGN_12V_ADC", "BL_PWM", "LED_A", "LED_K", "USB_DP", "USB_DN", "VBUS", "5V_MAIN", "VBAT",
          "12V_PROT", "5V_BOOST", "SHUTDOWN_REQ", "SYS_ALIVE", "SUP_UART_TX", "SUP_UART_RX", "TFP401_SCDT"}

# Block size (w, h), blocks per row, height of the chips and of the small parts in a block, small parts per row, row spacing
# bare_y replaces small_y in blocks without chips
SHEETS = [
    dict(key="power", name="Power", paper="A1", w=190.5, h=127.0, cols=4, chip_y=40, small_y=78, slots=10, row=33.02,
         note="Values and reasons: docs/power-budget.md section 4", blocks=power_sheet.BLOCKS, flags=power_sheet.FLAGS),
    dict(key="supervisor", name="Supervisor and sensors", paper="A2", w=182.88, h=175.26, cols=3, chip_y=57,
         small_y=109, slots=9, row=43.18, note="Pin map: hardware/rydex-carrier/docs/pinmap.md",
         blocks=supervisor_sheet.BLOCKS, flags=[]),
    dict(key="display", name="Display", paper="A1", w=190.5, h=203.2, cols=4, chip_y=90, small_y=172, bare_y=45,
         slots=10, row=43.18, note="Pin map: hardware/rydex-carrier/docs/pinmap.md",
         blocks=display_sheet.BLOCKS, flags=display_sheet.FLAGS),
    dict(key="radxa", name="Radxa and GPS", paper="A2", w=182.88, h=160.02, cols=3, chip_y=52, small_y=104,
         bare_y=45, slots=9, row=35.56, note="Pin map: hardware/rydex-carrier/docs/pinmap.md",
         blocks=radxa_sheet.BLOCKS, flags=[]),
]


def parts():
    for sheet in SHEETS:
        for _, big, small in sheet["blocks"]:
            yield from big
            yield from small


# ---------------------------------------------------------------- KiCad output
def uid(*k):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "rydex/" + "/".join(map(str, k))))


ROOT = uid("power", "root")


def block_at(s, i):
    """The balanced (...) text starting at i, ignoring brackets inside strings."""
    depth = j = 0
    quoted = False
    for j in range(i, len(s)):
        ch = s[j]
        if quoted:
            quoted = ch != '"' or s[j - 1] == "\\"
        elif ch == '"':
            quoted = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if not depth:
                break
    return s[i:j + 1]


class Symbols:
    def __init__(self, kicad_dir):
        self.dir, self.files, self.cache = Path(kicad_dir), {}, {}

    def get(self, lib_id):
        if lib_id not in self.cache:
            lib, name = lib_id.split(":")
            path = LIB if lib == "rydex" else self.dir / f"{lib}.kicad_sym"
            text = self.files.setdefault(lib, path.read_text() if path.exists() else self._split(lib, name))
            m = re.search(r'\(symbol\s+"' + re.escape(name) + '"', text)
            body = block_at(text, m.start())
            assert "(extends" not in body, lib_id
            pins = {}
            for p in re.finditer(r"\(pin\s+\w+\s+\w+", body):
                b = block_at(body, p.start())
                x, y, a = map(float, re.search(r"\(at\s+(\S+)\s+(\S+)\s+([^\s)]+)", b).groups())
                pins[re.search(r'\(number\s+"([^"]+)"', b).group(1)] = (x, y, int(a))
            fp = re.search(r'\(property\s+"Footprint"\s+"([^"]*)"', body).group(1)
            self.cache[lib_id] = body.replace(f'"{name}"', f'"{lib_id}"', 1), pins, fp
        return self.cache[lib_id]

    def _split(self, lib, name):  # newer KiCad ships one file per symbol
        return (self.dir / f"{lib}.kicad_symdir" / f"{name}.kicad_sym").read_text()


def prop(key, val, x, y, hide=False, just=""):
    return (f'(property "{key}" "{val}" (at {x:g} {y:g} 0) (effects (font (size 1.27 1.27))'
            f'{f" (justify {just})" if just else ""}{" (hide yes)" if hide else ""}))')


class Sheet:
    def __init__(self, syms, key):
        self.syms, self.key, self.used, self.out, self.n = syms, key, {}, [], 0
        self.path = uid(key, "sheet")

    def label(self, net, x, y, ang):
        self.n += 1
        just = "right" if ang in (180, 270) else "left"
        kind, shape = ("global_label", " (shape passive)") if net in GLOBAL else ("label", "")
        self.out.append(f'({kind} "{net}"{shape} (at {x:g} {y:g} {ang}) (effects (font (size 1.27 1.27)) '
                        f'(justify {just})) (uuid "{uid(self.key, "l", self.n)}"))')

    def wire(self, x1, y1, x2, y2):
        self.n += 1
        self.out.append(f'(wire (pts (xy {x1:g} {y1:g}) (xy {x2:g} {y2:g})) (stroke (width 0) (type default)) '
                        f'(uuid "{uid(self.key, "w", self.n)}"))')

    def text(self, t, x, y, size):
        self.n += 1
        t = t.replace("\n", "\\n")
        self.out.append(f'(text "{t}" (exclude_from_sim no) (at {x:g} {y:g} 0) (effects (font (size {size} {size})) '
                        f'(justify left top)) (uuid "{uid(self.key, "t", self.n)}"))')

    def box(self, x, y, w, h):
        self.n += 1
        self.out.append(f'(rectangle (start {x:g} {y:g}) (end {x + w:g} {y + h:g}) (stroke (width 0.2) (type dash)) '
                        f'(fill (type none)) (uuid "{uid(self.key, "b", self.n)}"))')

    def part(self, ref, lib_id, val, fp, lcsc, nets, x, y, tag=(0, 0), just="left"):
        body, pins, own_fp = self.syms.get(lib_id)
        self.used[lib_id] = body
        assert set(pins) == set(nets), (ref, set(pins) ^ set(nets))
        tx, ty = x + tag[0], y + tag[1]
        hide = ref.startswith("#")
        self.out.append(
            f'(symbol (lib_id "{lib_id}") (at {x:g} {y:g} 0) (unit 1) (exclude_from_sim no) (in_bom {"no" if ref.startswith(("JP", "TP", "H")) else "yes"}) (on_board yes) '
            f'(dnp no) (uuid "{uid(self.key, "s", ref)}") {prop("Reference", ref, tx, ty, hide, just)} '
            f'{prop("Value", val, tx, ty + 2.54, hide, just)} {prop("Footprint", fp or own_fp, x, y, True)} '
            f'{prop("LCSC", lcsc, x, y, True)} (instances (project "{PROJECT}" (path "/{ROOT}/{self.path}" '
            f'(reference "{ref}") (unit 1)))))')
        for num, net in nets.items():
            px, py, a = pins[num]
            px, py = x + px, y - py
            if net is None:
                self.out.append(f'(no_connect (at {px:g} {py:g}) (uuid "{uid(self.key, "nc", ref, num)}"))')
                continue
            # Pin angle points into the symbol; the label goes the other way.
            dx, dy, la = {0: (-1, 0, 180), 180: (1, 0, 0), 90: (0, 1, 270), 270: (0, -1, 90)}[a]
            # Local names have no box, so on a chip they sit further out, clear of the boxed ones.
            reach = 15.24 if len(nets) > 2 and net not in GLOBAL and dx else 2.54
            ex, ey = px + reach * dx, py + reach * dy
            self.wire(px, py, ex, ey)
            self.label(net, ex, ey, la)


def extents(pins):
    xs, ys = [p[0] for p in pins.values()], [p[1] for p in pins.values()]
    return min(xs), max(xs), min(ys), max(ys)


def snap(v):
    return round(v / 2.54) * 2.54


def build(syms, spec):
    key = spec["key"]
    sh = Sheet(syms, key)
    W, H, PITCH = spec["w"], spec["h"], 17.78
    for i, (title, big, small) in enumerate(spec["blocks"]):
        x0, y0 = snap(15 + (i % spec["cols"]) * (W + 5)), snap(15 + (i // spec["cols"]) * (H + 5))
        sh.box(x0, y0, W, H)
        sh.text(title, x0 + 2, y0 + 2, 2)
        cx = x0 + 45.72 if len(big) > 1 else x0 + W / 2
        step = (W - 50) / max(1, len(big))
        for k, (ref, lib_id, val, fp, lcsc, nets) in enumerate(big):
            l, rr, lo, hi = extents(sh.syms.get(lib_id)[1])
            top_pin = any(p[2] == 270 for p in sh.syms.get(lib_id)[1].values())  # its label takes the usual name spot
            sh.part(ref, lib_id, val, fp, lcsc, nets, snap(cx + k * step), snap(y0 + spec["chip_y"]),
                    (rr + 5.08, -1.27) if top_pin else (0, -hi - 7.62), "left" if top_pin else "")
        slot = row = 0
        small_y = spec["small_y"] if big else spec.get("bare_y", spec["small_y"])
        for ref, lib_id, val, fp, lcsc, nets in small:
            horizontal = sh.syms.get(lib_id)[1]["1"][2] in (0, 180)
            width = 3 if horizontal else 1
            if slot + width > spec["slots"]:
                slot, row = 0, row + 1
            sh.part(ref, lib_id, val, fp, lcsc, nets, snap(x0 + 12.7 + (slot + width // 2) * PITCH),
                    snap(y0 + small_y + row * spec["row"]), (0, -7.62 if lib_id == "Switch:SW_Push" else -5.08) if horizontal else (2.54, -1.27),
                    "" if horizontal else "left")
            slot += width
    fy = snap(15 + -(-len(spec["blocks"]) // spec["cols"]) * (H + 5) + 15)
    first_flag = 1 + sum(len(other["flags"]) for other in SHEETS[:SHEETS.index(spec)])
    for k, net in enumerate(spec["flags"]):
        sh.part(f"#FLG{first_flag + k:02d}", "power:PWR_FLAG", "PWR_FLAG", "", "", {"1": net}, snap(30 + k * 25.4), fy)
    libs = "\n".join(sh.used.values())
    return (f'(kicad_sch (version 20250114) (generator "rydex_gen") (generator_version "1") (uuid "{uid(key, key)}") '
            f'(paper "{spec["paper"]}") (title_block (title "RydeX carrier: {spec["name"].lower()}") (rev "0.1") '
            f'(comment 1 "{spec["note"]}"))\n(lib_symbols {libs})\n'
            + "\n".join(sh.out) + "\n)\n")


def root():
    out = []
    for i, spec in enumerate(SHEETS):
        y, key = 40 + i * 45, spec["key"]
        out.append(
            f'(sheet (at 40 {y}) (size 60 30) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) '
            f'(stroke (width 0.15) (type solid)) (fill (color 0 0 0 0)) (uuid "{uid(key, "sheet")}") '
            f'(property "Sheetname" "{spec["name"]}" (at 40 {y - 1} 0) (effects (font (size 1.27 1.27)) (justify left bottom))) '
            f'(property "Sheetfile" "{key}.kicad_sch" (at 40 {y + 31} 0) (effects (font (size 1.27 1.27)) (justify left top))) '
            f'(instances (project "{PROJECT}" (path "/{ROOT}" (page "{i + 2}")))))\n')
    return (f'(kicad_sch (version 20250114) (generator "rydex_gen") (generator_version "1") (uuid "{ROOT}") (paper "A4") '
            f'(title_block (title "RydeX carrier") (rev "0.1")) (lib_symbols)\n{"".join(out)}'
            f'(sheet_instances (path "/" (page "1")))\n)\n')


if __name__ == "__main__":
    refs = [p[0] for p in parts()]
    assert len(refs) == len(set(refs)), {ref for ref in refs if refs.count(ref) > 1}
    symbols = Symbols(sys.argv[1])
    for spec in SHEETS:
        (OUT / f"{spec['key']}.kicad_sch").write_text(build(symbols, spec))
    (OUT / f"{PROJECT}.kicad_sch").write_text(root())
