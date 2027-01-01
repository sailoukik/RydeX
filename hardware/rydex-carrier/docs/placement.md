# Board Outline and Placement (2027-01-01)

![Placement](placement.png)

100 × 80 mm, 4 layers, all parts on one side. The parts face the back of the unit, away from the rider. No tracks are drawn yet.

## Why it is laid out this way

* **Screen cable:** it folds behind the panel, comes through the slot and plugs into `J8`.
  * Seen from the front, the cable leaves the bottom edge left of centre, with pin 1 at the outer end and contacts facing forward. From the back, pin 1 is on the right with contacts facing up, which is how `J8` is numbered. It needs no twist.
  * Source: the Display Visions `EA TFT050-84AINN` drawing (same outline, cable position and pin order) labels pin 40 at the inner end. DWIN's own drawing agrees: its backlight leads, pins 1 and 2, join at the outer end.
  * **Still check the real panel with a meter before plugging it in.** The slot position assumes about 4 mm of cable is used by the fold, and the cable length varies by 1 mm.
* **Radxa:** 11 mm above the board on `J9`, HDMI side facing the left edge. A short micro-HDMI to micro-HDMI lead joins it to `J7`, 20 mm along and about 12 mm lower.
* **GPS and ESP32** sit on the right, furthest from HDMI. The ESP32's antenna is at the board edge.
* **Heat and noise:** the 12V converter and its coil are at the bottom right, about 45 mm from the compass.

## Enclosure changes needed

`enclosure/rydex_housing.scad` is not changed yet. Inside space now and needed:

| | Now | Needed | Reason |
| :--- | :--- | :--- | :--- |
| Width | 133.5 mm | 137.5 mm | 34 mm beside the board for the battery and HDMI lead |
| Height | 88.6 mm | 88.6 mm | Fits, board 1 mm from the bottom wall |
| Depth | 24.8 mm | about 28 mm | Panel 3 + cable gap 4 + board 1.6 + Radxa 11 + 1.6 + its parts 3.5, plus clearance |

* Battery space: about 34 × 50 × 10 mm.
* A sealed USB-C opening in the bottom wall, a small clear window over the light sensor `U16`, and a breather membrane for the pressure sensor `U15`.
* `J5` and `J6` face the top edge, with about 7 mm for their plugs and wires.

## How it is made

`tools/board_plan.py` holds the chosen positions. `tools/place_board.py` finds places for the small parts, `tools/build_board.py` writes the KiCad board and `tools/draw_plan.py` the picture. `build_board.py` overwrites the board, so stop using it once tracks are drawn.

## Checked

* KiCad's rule check: no errors, no overlaps, board and schematic agree. 499 connections are still to be drawn. 61 warnings are about printed labels only.
* Each chip's supply pins have a capacitor within 5 mm. This check led to three new 1 µF capacitors: `C87` at `U2`, `C88` and `C89` at `U3`.
