#!/usr/bin/env python3
"""Draws the power sheet from the connection list below (docs/power-budget.md §4).

    tools/gen_power_sheet.py KICAD_SYMBOL_DIR

Overwrites power.kicad_sch, so stop using it once the sheet is edited by hand.
check_netlist.py compares KiCad's own netlist with this list.
"""
import re
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
OUT = HERE / "elec/layout/default"
LIB = HERE / "elec/lib/rydex.kicad_sym"
PROJECT = "rydex-carrier"

# Nets other sheets use. Everything else stays local to this sheet.
GLOBAL = {"GND", "5V_SYS", "5V_RADXA", "+3V3", "3V3_SW", "3V0_BCKP", "RADXA_5V_EN", "BOOST_EN", "PWR_BTN",
          "VBAT_ADC", "IGN_12V_ADC", "BL_PWM", "LED_A", "LED_K", "USB_DP", "USB_DN", "VBUS", "5V_MAIN", "VBAT",
          "12V_PROT", "5V_BOOST"}
# Nets fed through a connector, inductor or bead, so KiCad cannot see a source.
FLAGS = ["GND", "+12V_IN", "12V_PROT", "12V_BUCK", "5V_MAIN", "VBUS", "VBAT", "+3V3"]

R, C = "Device:R", "Device:C"
FP = {"R": "Resistor_SMD:R_0402_1005Metric", "C4": "Capacitor_SMD:C_0402_1005Metric",
      "C6": "Capacitor_SMD:C_0603_1608Metric", "C8": "Capacitor_SMD:C_0805_2012Metric",
      "C12": "Capacitor_SMD:C_1206_3216Metric", "C1210": "Capacitor_SMD:C_1210_3225Metric"}


def r(ref, val, a, b, fp="R"):
    return (ref, R, val, FP.get(fp, fp), "", {"1": a, "2": b})


def c(ref, val, a, b="GND", fp="C4"):
    return (ref, C, val, FP[fp], "", {"1": a, "2": b})


def two(ref, sym, val, fp, lcsc, a, b):
    return (ref, sym, val, fp, lcsc, {"1": a, "2": b})


G = "GND"
NC = None
# title, big parts, small two-pin parts
BLOCKS = [
    ("12V INPUT PROTECTION\n3A fuse is in the bike harness", [
        ("J1", "Connector_Generic:Conn_01x02", "12V_IGN", "Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical", "",
         {"1": "+12V_IN", "2": G}),
        ("Q1", "rydex:AO4421", "AO4421", None, "C33484",
         {**{p: "12V_PROT" for p in "123"}, "4": "Q1_G", **{p: "+12V_IN" for p in "5678"}}),
    ], [r("R1", "100k", "Q1_G", G),
        two("FB1", "Device:FerriteBead", "600R 3A", "Inductor_SMD:L_1206_3216Metric", "C357023", "12V_PROT", "12V_BUCK"),
        two("C1", "Device:C_Polarized", "47u 50V", "Capacitor_SMD:CP_Elec_6.3x7.7", "C72523", "12V_BUCK", G),
        c("C2", "10u 50V", "12V_BUCK", fp="C1210"),
        ("D1", "rydex:SMCJ18CA_C438205", "SMCJ18CA", None, "C438205", {"1": "+12V_IN", "2": G}),
        ("D2", "rydex:BZT52C12_C43491", "BZT52C12", None, "C43491", {"1": "12V_PROT", "2": "Q1_G"})]),
    ("12V TO 5.1V BUCK\nOn above ~7.1V, off below ~6.5V", [
        ("U1", "rydex:LMR33630ADDAR", "LMR33630ADDAR", None, "C841384",
         {"1": G, "2": "12V_BUCK", "3": "BUCK_EN", "4": NC, "5": "BUCK_FB", "6": "BUCK_VCC", "7": "BUCK_BOOT",
          "8": "BUCK_SW", "9": G}),
    ], [r("R2", "100k", "12V_BUCK", "BUCK_EN"), r("R3", "21k", "BUCK_EN", G),
        c("C3", "10u 50V", "12V_BUCK", fp="C1210"), c("C4", "220n 50V", "12V_BUCK", fp="C6"),
        c("C5", "1u", "BUCK_VCC"), c("C6", "100n", "BUCK_BOOT", "BUCK_SW"),
        two("L1", "Device:L", "10u 4.5A", "Inductor_SMD:L_Changjiang_FXL0630", "C167223", "BUCK_SW", "5V_MAIN"),
        r("R4", "100k", "5V_MAIN", "BUCK_FB"), r("R5", "24.3k", "BUCK_FB", G),
        *[c(f"C{n}", "22u 10V", "5V_MAIN", fp="C12") for n in (7, 8, 9, 10)]]),
    ("BIKE / BATTERY 5V SWITCH\nTo battery below ~4.5V", [
        ("U2", "rydex:TPS2121RUXR", "TPS2121RUXR", None, "C485916",
         {"1": "5V_SYS", "8": "5V_SYS", "7": "5V_MAIN", "2": "5V_BOOST", "6": "MUX_PR1", "3": "MUX_CP2", "5": G,
          "4": G, "9": G, "10": "MUX_ILM", "11": "MUX_SS", "12": G}),
    ], [r("R6", "20.5k", "5V_MAIN", "MUX_PR1"), r("R7", "10k", "MUX_PR1", G),
        r("R8", "24.9k", "5V_BOOST", "MUX_CP2"), r("R9", "10k", "MUX_CP2", G),
        r("R10", "30.1k", "MUX_ILM", G), c("C11", "100n", "MUX_SS"),
        c("C12", "22u 10V", "5V_SYS", fp="C12"), c("C13", "22u 10V", "5V_SYS", fp="C12"),
        two("C14", "Device:C_Polarized", "100u 10V", "Capacitor_Tantalum_SMD:CP_EIA-7343-15_Kemet-W", "C19192481",
            "5V_SYS", G)]),
    ("USB-C / SOLAR INPUT\nCharges only. Cut off above ~6V", [
        ("J2", "rydex:TYPE-C-31-M-12", "TYPE-C-31-M-12", None, "C165948",
         {"A1B12": G, "B1A12": G, "A4B9": "VBUS", "B4A9": "VBUS", "A5": "USB_CC1", "B5": "USB_CC2",
          "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DN", "B7": "USB_DN", "A8": NC, "B8": NC,
          "1": G, "2": G, "3": G, "4": G}),
        ("U3", "rydex:TPS2121RUXR", "TPS2121RUXR", None, "C485916",
         {"1": "CHG_IN", "8": "CHG_IN", "7": "5V_MAIN", "2": "VBUS", "6": "CHG_PR1", "3": G, "5": G,
          "4": "CHG_OV2", "9": G, "10": "CHG_ILM", "11": "CHG_SS", "12": G}),
    ], [r("R11", "5.1k", "USB_CC1", G), r("R12", "5.1k", "USB_CC2", G), c("C15", "4.7u 25V", "VBUS", fp="C8"),
        r("R13", "33k", "5V_MAIN", "CHG_PR1"), r("R14", "10k", "CHG_PR1", G),
        r("R15", "46.4k", "VBUS", "CHG_OV2"), r("R16", "10k", "CHG_OV2", G),
        r("R17", "80.6k", "CHG_ILM", G), c("C16", "100n", "CHG_SS")]),
    ("LIPO CHARGER 0.4A\nOUT is unused", [
        ("U4", "rydex:BQ24075RGTR", "BQ24075RGTR", None, "C15464",
         {"1": "BAT_NTC", "2": "VBAT", "3": "VBAT", "4": G, "5": "CHG_IN", "6": G, "7": NC, "8": G, "9": "CHG_LED",
          "10": "CHG_OUT", "11": "CHG_OUT", "12": "BQ_ILIM", "13": "CHG_IN", "14": "BQ_TMR", "15": G,
          "16": "BQ_ISET", "17": G}),
        ("J3", "Connector_Generic:Conn_01x03", "LIPO_1S", "Connector_JST:JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical", "",
         {"1": "VBAT", "2": "BAT_NTC", "3": G}),
    ], [c("C17", "4.7u 25V", "CHG_IN", fp="C8"), c("C18", "4.7u 10V", "CHG_OUT", fp="C6"),
        c("C19", "10u 10V", "VBAT", fp="C8"), r("R18", "2k", "BQ_ILIM", G), r("R19", "2.2k", "BQ_ISET", G),
        r("R20", "68k", "BQ_TMR", G), r("R21", "1k", "CHG_IN", "CHG_LED_A"),
        two("D3", "Device:LED", "CHG", "LED_SMD:LED_0603_1608Metric", "", "CHG_LED", "CHG_LED_A")]),
    ("LIPO TO 5.1V BOOST", [
        ("U5", "rydex:TPS61235PRWLR", "TPS61235PRWLR", None, "C544673",
         {"1": G, "2": "BST_SW", "3": "VBAT", "4": G, "5": G, "6": "5V_BOOST", "7": "BOOST_ON", "8": NC,
          "9": "5V_BOOST"}),
    ], [two("L2", "Device:L", "1u 8.5A", "Inductor_SMD:L_Changjiang_FXL0530", "C5349680", "VBAT", "BST_SW"),
        c("C20", "22u 10V", "VBAT", fp="C12"), c("C21", "100n", "VBAT"),
        *[c(f"C{n}", "22u 10V", "5V_BOOST", fp="C12") for n in (22, 23, 24)], c("C25", "100n", "5V_BOOST")]),
    ("BATTERY START\nButton or supervisor holds boost on", [
        ("D4", "rydex:BAT54C,215", "BAT54C", None, "C37704", {"1": "BOOST_EN", "2": "BTN_RAW", "3": "BOOST_ON"}),
        ("J4", "Connector_Generic:Conn_01x02", "PWR_BUTTON", "Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical", "",
         {"1": "BTN_FEED", "2": "BTN_RAW"}),
    ], [r("R22", "1k", "VBAT", "BTN_FEED"), r("R23", "4.7k", "BTN_RAW", G), r("R24", "100k", "BOOST_ON", G),
        r("R25", "100k", "BOOST_EN", G), r("R26", "10k", "BTN_RAW", "PWR_BTN")]),
    ("RADXA 5V SWITCH", [
        ("U6", "rydex:TPS22965DSGR", "TPS22965DSGR", None, "C122837",
         {"1": "5V_SYS", "2": "5V_SYS", "3": "RADXA_5V_EN", "4": "5V_SYS", "5": G, "6": "RSW_CT", "7": "5V_RADXA",
          "8": "5V_RADXA", "9": G}),
    ], [r("R27", "100k", "RADXA_5V_EN", G), c("C26", "4.7n", "RSW_CT"), c("C27", "1u", "5V_SYS"),
        c("C28", "22u 10V", "5V_RADXA", fp="C12"), c("C29", "100n", "5V_RADXA")]),
    ("3.3V BUCK", [
        ("U7", "rydex:TLV62569DBVR", "TLV62569DBVR", None, "C141836",
         {"1": "5V_SYS", "2": G, "3": "V33_SW", "4": "5V_SYS", "5": "V33_FB"}),
    ], [c("C30", "10u 10V", "5V_SYS", fp="C8"),
        two("L3", "Device:L", "2.2u 4.5A", "Inductor_SMD:L_Changjiang_FXL0420", "C167206", "V33_SW", "+3V3"),
        r("R28", "45.3k", "+3V3", "V33_FB"), r("R29", "10k", "V33_FB", G),
        c("C31", "22u 10V", "+3V3", fp="C8"), c("C32", "100n", "+3V3")]),
    ("DISPLAY / GNSS 3.3V SWITCH\nand always-on GNSS backup", [
        ("U8", "rydex:TPS22918DBVR", "TPS22918DBVR", None, "C131941",
         {"1": "+3V3", "2": G, "3": "RADXA_5V_EN", "4": "DSW_CT", "5": "3V3_SW", "6": "3V3_SW"}),
        ("U9", "rydex:XC6206P302MR_C5148691", "XC6206P302MR", None, "C5148691",
         {"1": G, "2": "3V0_BCKP", "3": "VBAT"}),
    ], [c("C33", "1n", "DSW_CT"), c("C34", "1u", "+3V3"), c("C35", "10u 10V", "3V3_SW", fp="C8"),
        c("C36", "1u", "VBAT"), c("C37", "1u", "3V0_BCKP")]),
    ("BACKLIGHT DRIVER 100mA\nFeeds the panel LED string", [
        ("U10", "rydex:TPS61165DBVR", "TPS61165DBVR", None, "C58756",
         {"1": "5V_SYS", "2": "BL_PWM", "3": "BL_SW", "4": G, "5": "BL_COMP", "6": "LED_K"}),
    ], [two("L4", "Device:L", "10u 1.6A", "Inductor_SMD:L_Changjiang_FXL0420", "C177242", "5V_SYS", "BL_SW"),
        two("D5", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", "C2943878", "LED_A", "BL_SW"),
        r("R30", "2.0 1%", "LED_K", G, "Resistor_SMD:R_0603_1608Metric"), r("R31", "10k", "BL_PWM", G),
        c("C38", "220n", "BL_COMP"), c("C39", "4.7u 10V", "5V_SYS", fp="C6"), c("C40", "1u 50V", "LED_A", fp="C8")]),
    ("VOLTAGE SENSING", [], [
        r("R32", "28.7k", "12V_PROT", "IGN_DIV"), r("R33", "5.49k", "IGN_DIV", G),
        r("R34", "10k", "IGN_DIV", "IGN_12V_ADC"), c("C41", "100n", "IGN_12V_ADC"),
        r("R35", "1M", "VBAT", "VBAT_ADC"), r("R36", "1M", "VBAT_ADC", G), c("C42", "100n", "VBAT_ADC")]),
]


def parts():
    for _, big, small in BLOCKS:
        yield from big
        yield from small


# ---------------------------------------------------------------- KiCad output
def uid(*k):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "rydex/power/" + "/".join(map(str, k))))


ROOT, SHEET = uid("root"), uid("sheet")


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
    def __init__(self, syms):
        self.syms, self.used, self.out, self.n = syms, {}, [], 0

    def label(self, net, x, y, ang):
        self.n += 1
        just = "right" if ang in (180, 270) else "left"
        kind, shape = ("global_label", " (shape passive)") if net in GLOBAL else ("label", "")
        self.out.append(f'({kind} "{net}"{shape} (at {x:g} {y:g} {ang}) (effects (font (size 1.27 1.27)) '
                        f'(justify {just})) (uuid "{uid("l", self.n)}"))')

    def wire(self, x1, y1, x2, y2):
        self.n += 1
        self.out.append(f'(wire (pts (xy {x1:g} {y1:g}) (xy {x2:g} {y2:g})) (stroke (width 0) (type default)) '
                        f'(uuid "{uid("w", self.n)}"))')

    def text(self, t, x, y, size):
        self.n += 1
        t = t.replace("\n", "\\n")
        self.out.append(f'(text "{t}" (exclude_from_sim no) (at {x:g} {y:g} 0) (effects (font (size {size} {size})) '
                        f'(justify left top)) (uuid "{uid("t", self.n)}"))')

    def box(self, x, y, w, h):
        self.n += 1
        self.out.append(f'(rectangle (start {x:g} {y:g}) (end {x + w:g} {y + h:g}) (stroke (width 0.2) (type dash)) '
                        f'(fill (type none)) (uuid "{uid("b", self.n)}"))')

    def part(self, ref, lib_id, val, fp, lcsc, nets, x, y, tag=(0, 0), just="left"):
        body, pins, own_fp = self.syms.get(lib_id)
        self.used[lib_id] = body
        assert set(pins) == set(nets), (ref, set(pins) ^ set(nets))
        tx, ty = x + tag[0], y + tag[1]
        hide = ref.startswith("#")
        self.out.append(
            f'(symbol (lib_id "{lib_id}") (at {x:g} {y:g} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) '
            f'(dnp no) (uuid "{uid("s", ref)}") {prop("Reference", ref, tx, ty, hide, just)} '
            f'{prop("Value", val, tx, ty + 2.54, hide, just)} {prop("Footprint", fp or own_fp, x, y, True)} '
            f'{prop("LCSC", lcsc, x, y, True)} (instances (project "{PROJECT}" (path "/{ROOT}/{SHEET}" '
            f'(reference "{ref}") (unit 1)))))')
        for num, net in nets.items():
            px, py, a = pins[num]
            px, py = x + px, y - py
            if net is None:
                self.out.append(f'(no_connect (at {px:g} {py:g}) (uuid "{uid("nc", ref, num)}"))')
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


def build(kicad_dir):
    sh = Sheet(Symbols(kicad_dir))
    W, H, PITCH = 190.5, 127.0, 17.78
    for i, (title, big, small) in enumerate(BLOCKS):
        x0, y0 = snap(15 + (i % 4) * (W + 5)), snap(15 + (i // 4) * (H + 5))
        sh.box(x0, y0, W, H)
        sh.text(title, x0 + 2, y0 + 2, 2)
        cx = x0 + 45.72 if len(big) > 1 else x0 + W / 2
        step = (W - 50) / max(1, len(big))
        for k, (ref, lib_id, val, fp, lcsc, nets) in enumerate(big):
            l, rr, lo, hi = extents(sh.syms.get(lib_id)[1])
            sh.part(ref, lib_id, val, fp, lcsc, nets, snap(cx + k * step), snap(y0 + 40), (0, -hi - 7.62), "")
        slot = row = 0
        for ref, lib_id, val, fp, lcsc, nets in small:
            horizontal = sh.syms.get(lib_id)[1]["1"][2] in (0, 180)
            width = 3 if horizontal else 1
            if slot + width > 10:
                slot, row = 0, row + 1
            sh.part(ref, lib_id, val, fp, lcsc, nets, snap(x0 + 12.7 + (slot + width // 2) * PITCH),
                    snap(y0 + 78 + row * 33.02), (0, -5.08) if horizontal else (2.54, -1.27),
                    "" if horizontal else "left")
            slot += width
    fy = snap(15 + 3 * (H + 5) + 15)
    for k, net in enumerate(FLAGS):
        sh.part(f"#FLG{k + 1:02d}", "power:PWR_FLAG", "PWR_FLAG", "", "", {"1": net}, snap(30 + k * 25.4), fy)
    libs = "\n".join(sh.used.values())
    return (f'(kicad_sch (version 20250114) (generator "rydex_gen") (generator_version "1") (uuid "{uid("power")}") '
            f'(paper "A1") (title_block (title "RydeX carrier: power") (rev "0.1") '
            f'(comment 1 "Values and reasons: docs/power-budget.md section 4"))\n(lib_symbols {libs})\n'
            + "\n".join(sh.out) + "\n)\n")


def root():
    return (f'(kicad_sch (version 20250114) (generator "rydex_gen") (generator_version "1") (uuid "{ROOT}") (paper "A4") '
            f'(title_block (title "RydeX carrier") (rev "0.1")) (lib_symbols)\n'
            f'(sheet (at 40 40) (size 60 30) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) '
            f'(stroke (width 0.15) (type solid)) (fill (color 0 0 0 0)) (uuid "{SHEET}") '
            f'(property "Sheetname" "Power" (at 40 39 0) (effects (font (size 1.27 1.27)) (justify left bottom))) '
            f'(property "Sheetfile" "power.kicad_sch" (at 40 71 0) (effects (font (size 1.27 1.27)) (justify left top))) '
            f'(instances (project "{PROJECT}" (path "/{ROOT}" (page "2")))))\n'
            f'(sheet_instances (path "/" (page "1")))\n)\n')


if __name__ == "__main__":
    (OUT / "power.kicad_sch").write_text(build(sys.argv[1]))
    (OUT / f"{PROJECT}.kicad_sch").write_text(root())
