# Routing (2027-01-01)

![Copper](copper.png)

All 499 connections are drawn. KiCad reports no errors, and the board matches the schematic.

| Layer | Use |
| :--- | :--- |
| Front | Parts, signals, wide copper for strong currents |
| Second | Solid ground, no tracks |
| Third | Power areas: 5V, 3.3V, battery, boost. Ground elsewhere |
| Back | Signals, ground elsewhere |

Order it as 4 layers, 1.6 mm, JLCPCB stack-up `JLC04161H-3313`. Smallest track 0.15 mm, smallest hole 0.3 mm.

## Drawn by hand (in `tools/route_prepare.py`)

* **HDMI pairs:** both wires of each pair are equally long. 0.15 mm wide, meant to be about 100 Ω per pair. That width is an estimate, so check it in JLCPCB's impedance calculator before ordering.
* The HDMI socket and the converter need the pairs in opposite order, so each pair crosses over on the back of the board. The ESD chips' channels were reordered to suit (they are identical).
* GPS antenna line, heat holes, and the strong-current paths around the two power switches and the battery booster.

The rest was drawn by Freerouting 2.6.0, run without a network.

## Checked

| Check | Result |
| :--- | :--- |
| `check_drop.py`: voltage lost in each power path | 3 to 71 mV, at most 1 A per hole. The currents are assumed worst cases |
| `check_signals.py`: HDMI, screen clock, antenna, ground | HDMI wires equal to 0.01 mm. Screen data within 33 mm of the clock |
| `check_pads.py`: holes in small solder pads | None |
| Supply pins and their capacitors | Within 5 mm |
| `enclosure/tools/check_fit.sh` | Nothing touches |

KiCad's 10 warnings are harmless: 9 concern printed lines, 1 a ground hole that touches only one layer.

**Not checked:** heat, radio performance and interference, and anything on real hardware.

## Changing the board

`tools/make_board.sh` rebuilds and checks everything, and overwrites the board. The router is sensitive: a small change can leave a few connections open, and a run can take up to 30 minutes. For small changes, edit the board in KiCad and stop using the script.
