"""HDMI to panel sheet, docs/pinmap.md §2."""
from parts import G, NC, c, r, two

SW = "3V3_SW"
DVDD, OVDD, AVDD, PVDD = "TFP_DVDD", "TFP_OVDD", "TFP_AVDD", "TFP_PVDD"
FLAGS = [DVDD, OVDD, AVDD, PVDD, "HDMI_5V"]


def pins(numbers, net):
    return {str(n): net for n in numbers}


def bus(first, name):  # eight pins in a row, bit 0 first
    return {str(first + i): f"LCD_{name}{i}" for i in range(8)}


def esd(ref, a, b):
    """Pins 6, 7, 9 and 10 only carry the traces straight through. The four channels are identical, N comes first because
    that is the order at the HDMI socket."""
    return (ref, "Power_Protection:TPD4EUSB30", "TPD4E05U06DQAR", "Package_SON:USON-10_2.5x1.0mm_P0.5mm", "C138714",
            {"1": a + "N", "10": a + "N", "2": a + "P", "9": a + "P", "4": b + "N", "7": b + "N", "5": b + "P",
             "6": b + "P", "3": G, "8": G})


def jumper(ref, val, one, middle, three):  # joined 1-2 as made
    return (ref, "Jumper:SolderJumper_3_Bridged12", val, "Jumper:SolderJumper-3_P1.3mm_Bridged12_RoundedPad1.0x1.5mm",
            "", {"1": one, "2": middle, "3": three})


def supply(n, net, first_cap, small_caps):
    return [two(f"FB{n}", "Device:FerriteBead", "600R 0.5A", "Inductor_SMD:L_0603_1608Metric", "C19330", SW, net),
            c(f"C{first_cap}", "22u 10V", net, fp="C8"),
            *[c(f"C{first_cap + 1 + i}", "10n", net) for i in range(small_caps)]]


BLOCKS = [
    ("HDMI TO RGB CONVERTER\nJP1: clock edge. JP2: output strength, low is quieter for GPS", [
        ("U18", "rydex:TFP401APZPR", "TFP401AIPZPRQ1", None, "C32710523",
         {**pins((49, 50, 51, 52, 53, 54, 55, 56, *range(59, 67), *range(69, 76), 77, 40, 41, 42, 96), NC),
          **pins((5, 39, 68, 19, 28, 45, 58, 76, 79, 83, 87, 89, 92, 98, 101), G),
          **pins((6, 38, 67), DVDD), **pins((18, 29, 43, 57, 78), OVDD), **pins((82, 84, 88, 95), AVDD), "97": PVDD,
          "1": G, "4": G, **pins((2, 7, 9, 99), DVDD), "3": "TFP_ST", "100": "TFP_OCK_INV", "8": "TFP401_SCDT",
          **bus(10, "B"), **bus(20, "G"), **bus(30, "R"),
          "44": "TFP_CLK", "46": "LCD_DE", "47": "LCD_VSYNC", "48": "LCD_HSYNC",
          "80": "D2P", "81": "D2N", "85": "D1P", "86": "D1N", "90": "D0P", "91": "D0N", "93": "CKP", "94": "CKN"}),
    ], [jumper("JP1", "CLOCK EDGE", DVDD, "TFP_OCK_INV", G), jumper("JP2", "DRIVE", G, "TFP_ST", DVDD),
        r("R60", "22", "TFP_CLK", "LCD_PCLK"), r("R61", "1k", "TFP401_SCDT", "LCD_DISP")]),
    ("5.0in PANEL CONNECTOR\nDISP follows SCDT: panel wakes only with a picture", [
        ("J8", "rydex:FPC-05FB-40PH20", "LI80480C050HA9098", None, "C2856837",
         {"1": "LED_K", "2": "LED_A", "3": G, "4": SW, **bus(5, "R"), **bus(13, "G"), **bus(21, "B"), "29": G,
          "30": "LCD_PCLK", "31": "LCD_DISP", "32": "LCD_HSYNC", "33": "LCD_VSYNC", "34": "LCD_DE", "35": NC, "36": G,
          **pins(range(37, 41), NC), "41": G, "42": G}),
    ], [c("C59", "10u 10V", SW, fp="C8"), c("C60", "100n", SW)]),
    ("HDMI IN AND SCREEN ID CHIP\nJP3: bridge only to program the ID", [
        ("J7", "rydex:HDMI-101S", "HDMI-101S", None, "C720620",
         {"1": "HDMI_HPD", "2": NC, "3": "D2P", "4": G, "5": "D2N", "6": "D1P", "7": G, "8": "D1N", "9": "D0P",
          "10": G, "11": "D0N", "12": "CKP", "13": G, "14": "CKN", "15": NC, "16": G, "17": "DDC_SCL",
          "18": "DDC_SDA", "19": "HDMI_5V", "20": G}),
        ("U19", "rydex:AT24C02", "AT24C02", None, "C688857",
         {"1": G, "2": G, "3": G, "4": G, "5": "DDC_SDA", "6": "DDC_SCL", "7": "EDID_WP", "8": "HDMI_5V"}),
    ], [r("R62", "1k", "HDMI_5V", "HDMI_HPD"), r("R63", "47k", "HDMI_5V", "DDC_SCL"),
        r("R64", "10k", "HDMI_5V", "EDID_WP"), c("C61", "100n", "HDMI_5V"),
        two("JP3", "Jumper:SolderJumper_2_Open", "WRITE ID", "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm", "",
            "EDID_WP", G)]),
    ("HDMI STATIC PROTECTION\nNext to the HDMI socket", [esd("U20", "D1", "D2"), esd("U21", "CK", "D0")], []),
    ("CONVERTER SUPPLIES\nOne 10n at each supply pin", [],
     supply(2, DVDD, 62, 3) + supply(3, OVDD, 66, 5) + supply(4, AVDD, 72, 4) + supply(5, PVDD, 77, 3)),
]
