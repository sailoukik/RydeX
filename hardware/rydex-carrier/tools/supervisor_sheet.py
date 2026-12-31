"""ESP32-C3 supervisor, sensors, thumb pod and buzzer sheet, docs/pinmap.md §1 and §3."""
from parts import G, NC, c, r, two

V = "+3V3"
SDA, SCL = "I2C_SDA", "I2C_SCL"
SWITCH = ("Switch:SW_Push", "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", "C318884")


def switch(ref, val, a, b):
    return two(ref, SWITCH[0], val, *SWITCH[1:], a, b)


BUTTONS = ("UP", "DOWN", "ACTION", "BACK")

BLOCKS = [
    ("ESP32-C3 SUPERVISOR\nIO2, IO8 and IO9 must be high at reset", [
        ("U11", "rydex:ESP32-C3-MINI-1-N4", "ESP32-C3-MINI-1-N4", None, "C2838502",
         {**{str(p): G for p in (1, 2, 11, 14, *range(36, 54))},
          **{str(p): NC for p in (4, 7, 9, 10, 15, 17, 24, 25, 28, 29, 32, 33, 34, 35)},
          "3": V, "8": "ESP_EN", "12": "IGN_12V_ADC", "13": "VBAT_ADC", "5": SDA, "6": "RADXA_5V_EN",
          "18": "BUZZER_PWM", "19": "BL_PWM", "20": "SHUTDOWN_REQ", "21": "SYS_ALIVE", "22": SCL, "23": "ESP_BOOT",
          "16": "EXP_INT", "26": "ESP_DN", "27": "ESP_DP", "30": "SUP_UART_RX", "31": "ESP_TXD"}),
    ], [c("C43", "10u 10V", V, fp="C8"), c("C44", "100n", V),
        r("R37", "10k", V, "ESP_EN"), c("C45", "1u", "ESP_EN"), switch("SW1", "RESET", "ESP_EN", G),
        r("R38", "10k", V, "ESP_BOOT"),
        switch("SW2", "BOOT", "ESP_BOOT", G),
        r("R39", "10k", "SHUTDOWN_REQ", G), r("R40", "10k", "SYS_ALIVE", G),
        r("R41", "1k", "ESP_TXD", "SUP_UART_TX")]),
    ("USB PROGRAMMING\nESD part next to the USB-C socket", [
        # Clamp to +3V3, not VBUS: the ESP32's D+ pull-up would otherwise feed VBUS with no cable in.
        ("U12", "rydex:USBLC6-2SC6_C2827654", "USBLC6-2SC6", None, "C2827654",
         {"1": "USB_DP", "6": "USB_DP", "3": "USB_DN", "4": "USB_DN", "2": G, "5": V}),
    ], [r("R42", "22", "USB_DP", "ESP_DP"), r("R43", "22", "USB_DN", "ESP_DN"), c("C46", "100n", V)]),
    ("LEAN / CRASH AND COMPASS\nI2C 0x68 and 0x30", [
        ("U13", "rydex:BMI270", "BMI270", None, "C2836813",
         {"1": G, "2": NC, "3": NC, "4": "EXP_INT", "5": V, "6": G, "7": G, "8": V, "9": NC, "10": NC, "11": NC,
          "12": V, "13": SCL, "14": SDA}),
        ("U14", "rydex:MMC5603NJ", "MMC5603NJ", None, "C404328", {"A1": G, "A2": SCL, "B1": V, "B2": SDA}),
    ], [c("C47", "100n", V), c("C48", "100n", V), c("C49", "2.2u", V, fp="C6"),
        r("R44", "4.7k", V, SDA), r("R45", "4.7k", V, SCL)]),
    ("PRESSURE AND LIGHT\nI2C 0x76 and 0x10", [
        ("U15", "rydex:BME280", "BME280", None, "C92489",
         {"1": G, "2": V, "3": SDA, "4": SCL, "5": G, "6": V, "7": G, "8": V}),
        ("U16", "rydex:VEML7700-TT", "VEML7700-TT", None, "C1850416", {"1": SCL, "2": V, "3": G, "4": SDA}),
    ], [c("C50", "100n", V), c("C51", "100n", V), c("C52", "10u 10V", V, fp="C8"), c("C53", "100n", V)]),
    ("INPUT / OUTPUT EXPANDER AND THUMB POD\nI2C 0x20", [
        ("U17", "rydex:TCA9534PWR", "TCA9534PWR", None, "C783615",
         {"1": G, "2": G, "3": G, **{str(4 + i): f"BTN_{b}" for i, b in enumerate(BUTTONS)}, "8": G,
          "9": "TFP401_SCDT", "10": "AUX_FOG_EN", "11": "BOOST_EN", "12": "PWR_BTN", "13": "EXP_INT",
          "14": SCL, "15": SDA, "16": V}),
        ("J5", "Connector_Generic_MountingPin:Conn_01x05_MountingPin", "THUMB_POD",
         "Connector_JST:JST_GH_SM05B-GHS-TB_1x05-1MP_P1.25mm_Horizontal", "C189896",
         {**{str(1 + i): f"POD_{b}" for i, b in enumerate(BUTTONS)}, "5": G, "MP": G}),
    ], [part for i, b in enumerate(BUTTONS) for part in (
            r(f"R{46 + 2 * i}", "4.7k", V, f"POD_{b}"), c(f"C{54 + i}", "100n", f"POD_{b}"),
            r(f"R{47 + 2 * i}", "1k", f"POD_{b}", f"BTN_{b}"))]
       + [c("C58", "100n", V), r("R54", "10k", V, "EXP_INT"), r("R55", "100k", "TFP401_SCDT", G),
          r("R56", "100k", "AUX_FOG_EN", G)]),
    ("BUZZER\nSealed 5V piezo on a cable", [
        ("Q2", "Transistor_BJT:Q_NPN_BEC", "MMBT3904", "Package_TO_SOT_SMD:SOT-23", "C20526",
         {"1": "BUZ_B", "2": G, "3": "BUZ_OUT"}),
        ("J6", "Connector_Generic_MountingPin:Conn_01x02_MountingPin", "BUZZER",
         "Connector_JST:JST_GH_SM02B-GHS-TB_1x02-1MP_P1.25mm_Horizontal", "C189893",
         {"1": "5V_SYS", "2": "BUZ_OUT", "MP": G}),
    ], [r("R57", "1k", "BUZZER_PWM", "BUZ_B"), r("R58", "10k", "BUZZER_PWM", G), r("R59", "1k", "5V_SYS", "BUZ_OUT"),
        two("D6", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", "C2943878", "5V_SYS", "BUZ_OUT")]),
]
