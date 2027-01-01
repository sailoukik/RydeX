"""Radxa header and GNSS sheet, docs/pinmap.md §4."""
from parts import G, NC, c, r, two

SW = "3V3_SW"
HEADER = {2: "5V_RADXA", 4: "5V_RADXA", 8: "DBG_TX", 10: "DBG_RX", 16: "RADXA_RX4", 18: "RADXA_TX4",
          29: "RADXA_SHDN", 31: "RADXA_ALIVE", 32: "RADXA_TX5", 33: "SUP_UART_TX",
          **{p: G for p in (6, 9, 14, 20, 25, 30, 34, 39)}}


def pad(ref, net):
    return (ref, "Connector:TestPoint", net, "TestPoint:TestPoint_Pad_D1.5mm", "", {"1": net})


def hole(ref):
    return (ref, "Mechanical:MountingHole_Pad", "M2.5", "MountingHole:MountingHole_2.7mm_M2.5_Pad", "", {"1": G})


BLOCKS = [
    ("RADXA ZERO 3W SOCKET\nRadxa sits face up, header pins pointing down. Do not power it from its own USB-C here", [
        ("J9", "rydex:2.54-2*20", "RADXA_ZERO_3W", None, "C2977589", {str(p): HEADER.get(p, NC) for p in range(1, 41)}),
        # 1k in series: no useful current can flow into whichever side is switched off
    ], [c("C81", "22u 10V", "5V_RADXA", fp="C12"), c("C82", "100n", "5V_RADXA"),
        r("R65", "1k", "RADXA_SHDN", "SHUTDOWN_REQ"), r("R66", "1k", "RADXA_ALIVE", "SYS_ALIVE"),
        r("R67", "1k", "RADXA_TX5", "SUP_UART_RX"), r("R68", "1k", "RADXA_RX4", "GNSS_TXD"),
        r("R69", "1k", "RADXA_TX4", "GNSS_RXD")]),
    ("GPS RECEIVER\nActive 3.3V antenna on a cable. Remove R70 for a passive one", [
        ("U22", "rydex:MAX-M10S-00B", "MAX-M10S-00B", None, "C4153167",
         {"1": G, "2": "GNSS_TXD", "3": "GNSS_RXD", "4": NC, "5": NC, "6": "3V0_BCKP", "7": SW, "8": SW, "9": NC,
          "10": G, "11": "GNSS_RF", "12": G, "13": NC, "14": "GNSS_VCC_RF", "15": NC, "16": NC, "17": NC, "18": NC}),
        ("J10", "Connector:Conn_Coaxial", "GPS_ANTENNA", "Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical", "",
         {"1": "GNSS_RF", "2": G}),
    ], [c("C83", "10u 10V", SW, fp="C8"), c("C84", "100n", SW), c("C85", "100n", "3V0_BCKP"),
        # 33R keeps a shorted cable near 100 mA, VCC_RF allows 250 mA at most
        r("R70", "33 0.5W", "GNSS_VCC_RF", "ANT_BIAS", "Resistor_SMD:R_1206_3216Metric"), c("C86", "10n", "ANT_BIAS"),
        two("L5", "Device:L", "27n", "Inductor_SMD:L_0402_1005Metric", "", "ANT_BIAS", "GNSS_RF")]),
    ("LINUX CONSOLE PADS, RADXA STANDOFFS (H1-H4) AND BOARD SCREWS (H5-H7)\n1500000 baud, 3.3V", [],
     [pad("TP1", "DBG_TX"), pad("TP2", "DBG_RX"), pad("TP3", G), *[hole(f"H{n}") for n in range(1, 8)]]),
]
