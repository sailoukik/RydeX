"""Power sheet, docs/power-budget.md §4."""
from parts import G, NC, c, r, two

# Nets fed through a connector, inductor or bead, so KiCad cannot see a source.
FLAGS = ["GND", "+12V_IN", "12V_PROT", "12V_BUCK", "5V_MAIN", "VBUS", "VBAT", "+3V3"]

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
        c("C87", "1u", "5V_BOOST"), c("C12", "22u 10V", "5V_SYS", fp="C12"), c("C13", "22u 10V", "5V_SYS", fp="C12"),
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
        r("R17", "80.6k", "CHG_ILM", G), c("C88", "1u", "5V_MAIN"), c("C89", "1u", "CHG_IN"), c("C16", "100n", "CHG_SS")]),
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
        two("D5", "Device:D_Schottky", "RB160M-60", "Diode_SMD:D_SOD-123", "C77343", "LED_A", "BL_SW"),
        r("R30", "2.0 1%", "LED_K", G, "Resistor_SMD:R_0603_1608Metric"), r("R31", "10k", "BL_PWM", G),
        c("C38", "220n", "BL_COMP"), c("C39", "4.7u 10V", "5V_SYS", fp="C6"), c("C40", "1u 50V", "LED_A", fp="C8")]),
    ("VOLTAGE SENSING", [], [
        r("R32", "28.7k", "12V_PROT", "IGN_DIV"), r("R33", "5.49k", "IGN_DIV", G),
        r("R34", "10k", "IGN_DIV", "IGN_12V_ADC"), c("C41", "100n", "IGN_12V_ADC"),
        r("R35", "1M", "VBAT", "VBAT_ADC"), r("R36", "1M", "VBAT_ADC", G), c("C42", "100n", "VBAT_ADC")]),
]
