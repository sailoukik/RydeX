# Order files for JLCPCB (2027-01-01)

**Nothing has been ordered.** `tools/make_factory.sh` rebuilds everything here except this page.

| File | Upload as |
| :--- | :--- |
| `gerbers.zip` | Board files |
| `parts.csv` | BOM |
| `placement.csv` | CPL (part positions) |
| [`prices.md`](prices.md) | For reading only: every part with price and stock |

## Estimated cost for 2 assembled boards

| | |
| :--- | ---: |
| Parts, about $52 per board | $104 |
| Setup $25.56, stencil $8.21 | $34 |
| Loading 86 kinds of part at $1.53 each | $132 |
| Handling (from $14.93) and hand soldering ($3.58) | $19 |
| **Total before the items below** | **about $290** |

Not included: the bare boards, X-ray, shipping and Indian import duty. Only the live quote shows those. Fees are from JLCPCB's [price page](https://jlcpcb.com/help/article/pcb-assembly-price), updated 2026-10-22. They are charged once per order, so a second board adds little beyond its parts.

## Settings

* 4 layers, 100 × 80 mm, 1.6 mm, stack-up `JLC04161H-3313`, impedance control on, lead-free finish (ENIG suits the fine-pitch chips).
* **Standard** assembly, top side. The sensors and the ESP32 are marked as needing it.
* Turn on "confirm parts placement".

## Before paying

1. Put 0.15 mm wide tracks into JLCPCB's impedance calculator for this stack-up. They should be near 50 Ω.
2. In the placement preview, check these by eye:
   * `J1`, `J3`, `J4`: each plug's plastic sits inside its printed outline
   * `J10`, `D3`, `D5`, `C1`, `C14`
   * pin 1 of every chip, above all `U18`
3. `U18` (`TFP401AIPZPRQ1`) had only 44 in stock.
4. Finish the open checks in `hardware/schematic-notes.md`, and measure the real screen's cable first: a wrong cable direction would mean a new board.

## How it was checked

* Gerbers were read back by a separate program: all 11 layers present and the outline is 100 × 80 mm. The copper layers were compared with the design by eye.
* The parts list and placement hold the same 211 parts as the schematic. The rest are bare pads and screw holes.
* Resistor, capacitor and coil values match the catalogue text.
* Parts drawn from KiCad's own library were laid over JLCPCB's footprint, pad by pad, for turn and polarity. For `C1`, `D5` and `L2` JLCPCB's drawing was not available, so those rest on related parts.
* Chips were drawn from JLCPCB's own library, so they are assumed to need no turn.
