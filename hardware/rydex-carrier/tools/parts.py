"""Short forms for the parts used on every sheet: (ref, symbol, value, footprint, LCSC, {pin: net})."""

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
