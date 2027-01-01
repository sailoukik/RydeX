# Footprint Check (2027-01-01)

Pad positions, sizes and numbering of the footprints in `elec/lib/rydex.pretty/`, compared with the maker's drawing or with KiCad's own footprint for the same package. Every part's pins also match its footprint's pads by number.

| Part | Compared with | Result |
| :--- | :--- | :--- |
| `J8` screen cable `FPC-05FB-40PH20` | XUNPU drawing | Match |
| `J7` micro-HDMI `HDMI-101S` | XUNPU drawing | Match, including pin 1 side and pin order |
| `U18` converter (HTQFP-100) | TI drawing, KiCad | Match. Heat pad 5.44 mm, TI uses 5.2–5.6 mm |
| `U11` `ESP32-C3-MINI-1` | Espressif drawing | Match |
| `U5` `TPS61235P` | TI drawing | Match within 0.02 mm |
| `U2`, `U3` `TPS2121` | KiCad (TI RUX) | Match |
| `U14` `MMC5603NJ` | MEMSIC drawing | Match. Pads 0.20 mm, MEMSIC suggests 0.23 mm |
| `U16` `VEML7700` | Vishay drawing | Match, mounted looking up |
| `U22` `MAX-M10S` | KiCad (u-blox MAX) | Match within 0.05 mm |
| `U13` `BMI270`, `U15` `BME280` | KiCad (Bosch) | Same numbering. `BME280` pads are longer and reach further out |
| `U1`, `U4`, `U6`, `U17`, `Q1`, `U19`, SOT-23 parts, `D1`, `D2` | KiCad | Same numbering and pitch. Some pads are slightly shorter or longer |
| `J2` USB-C | KiCad (HRO) | Signal pads match, shield slots about 0.1 mm closer. Locating pegs changed to unplated holes |
| `J9` Radxa socket | Zhouri drawing | 2.54 mm grid matches. Numbering suits a Radxa sitting face up above the board; KiCad's own socket footprint is mirrored |
| `L1`–`L4` | Changjiang and APV drawings | Match (KiCad footprints) |

## Not checked against a drawing

* KiCad's own footprints for the JST, XH and `u.FL` connectors, buttons, `C1`, `C14`, jumpers and standard chip sizes. Only the package name was compared with the part listing.
* Heights and clearances, such as what fits under the Radxa (the socket is 8.5 mm tall).

## Found later by KiCad's rule check, now fixed

* `U18`: the nine holes under the heat pad had no pad number, so they were not connected to ground.
* `J2`: only 0.1 mm between the 5V and ground pads. Pads narrowed to 0.6 mm, leaving 0.2 mm.
* `U4`: heat pad reduced to 1.68 mm for 0.2 mm clearance.
