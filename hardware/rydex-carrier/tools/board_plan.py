"""Board outline and chosen positions, in mm from the top left corner, seen from the component side (the back of the unit).

The screen cable fixes J8 and the slot: docs/placement.md.
"""
W, H = 100, 80
SLOT = (47.8, 41.5, 70.8, 46.5)  # the 20.5 mm wide screen cable comes through here
RADXA = (0, 15, 30, 80)  # 11 mm above the board, low parts fit underneath

# ref: (x, y, rotation in degrees, counter-clockwise)
FIXED = {
    # Radxa, HDMI in
    "J9": (26.7, 47.4, 270), "H1": (3.5, 18.5, 0), "H2": (26.5, 18.5, 0), "H3": (3.5, 76.5, 0), "H4": (26.5, 76.5, 0),
    "J7": (4.1, 7, 270), "U20": (11.5, 9.8, 0), "U21": (11.5, 5, 0), "U19": (11, 24, 0),
    "TP1": (32.5, 35, 0), "TP2": (32.5, 38, 0), "TP3": (32.5, 41, 0),
    # screen
    "U18": (59.3, 15, 0), "J8": (59.3, 33.5, 0), "U10": (77, 33, 0), "L4": (77, 27.6, 0),
    # board screws
    "H5": (96.5, 3.5, 0), "H6": (96.5, 76.5, 0), "H7": (32, 3.5, 0),
    # sensors, pod, buzzer, GPS, ESP32
    "U16": (41, 3.2, 0), "J5": (73.6, 3.3, 180), "J6": (83.4, 3.3, 180), "Q2": (83.4, 9.3, 0), "U14": (71, 9.5, 0), "U13": (71, 14.5, 0),
    "U15": (71, 19, 0), "U17": (77, 12.5, 0), "U22": (92.2, 15, 180), "J10": (83.5, 14.5, 180), "U11": (88.9, 32, 270),
    # bottom edge
    "J3": (35, 76, 0), "J2": (51, 75, 0), "J4": (61, 76, 0), "SW1": (71, 76.7, 0), "SW2": (78.9, 76.7, 0), "J1": (86, 76, 0),
    # 12 V input and 5 V buck, right to left
    "D1": (95.2, 67.5, 90), "Q1": (87.5, 67.5, 180), "FB1": (86, 62.3, 0), "C1": (95.2, 57, 90), "C2": (89.8, 57.5, 270),
    "U1": (82.5, 56.5, 180), "C3": (89.8, 52.5, 270), "C4": (86.9, 57.7, 270), "L1": (73.5, 55.5, 180),
    # 5 V switches, charger, boost
    "U2": (62, 56, 0), "C14": (55, 52, 0), "U3": (58, 67.3, 0), "U4": (48, 59, 0), "U5": (37.5, 65, 0), "L2": (37.5, 58.5, 0),
    "U12": (50.8, 67.5, 90), "U6": (35.5, 24.5, 180),
    # 3.3 V
    "U7": (76, 44, 0), "L3": (82, 44.5, 180), "U8": (74, 38.5, 0), "U9": (93.5, 42.5, 0),
}

# Small parts that belong next to one particular chip, not wherever their net is closest
NEXT_TO = {"C87": "U2", "C88": "U3", "C89": "U3", "C41": "U11", "C42": "U11", "R60": "U18", "R42": "U11", "R43": "U11", "R31": "U10", "R41": "U11",
           "R68": "J9", "R69": "J9", "R65": "J9", "R66": "J9", "R67": "J9"}

# Real supply pins of the HDMI converter, each gets its own small capacitor. Its other pins on these nets only set options.
CONVERTER_SUPPLY = {"6", "38", "67", "18", "29", "43", "57", "78", "82", "84", "88", "95", "97"}
