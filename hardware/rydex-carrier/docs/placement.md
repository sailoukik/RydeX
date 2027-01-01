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

## Enclosure

`enclosure/rydex_housing.scad` is built around this board: 142 × 88.6 × 29.5 mm inside, checked for collisions by `enclosure/tools/check_fit.sh`. If a connector, screw hole or tall part moves, change the stand-ins there too.

* The board screws to a frame behind the screen (`H1`, `H3`, `H5`, `H6`, `H7`), not to the rear shell, because the screen cable plugs in from the back.
* Pins on the front of the board must be trimmed to 1 mm or less and taped, since the screen cable lies against them.

## How it is made

`tools/board_plan.py` holds the chosen positions. `tools/place_board.py` finds places for the small parts, `tools/build_board.py` writes the KiCad board and `tools/draw_plan.py` the picture. `build_board.py` overwrites the board, so stop using it once tracks are drawn.

## Checked

* KiCad's rule check: no errors, no overlaps, board and schematic agree. 499 connections are still to be drawn. 61 warnings are about printed labels only.
* Each chip's supply pins have a capacitor within 5 mm. This check led to three new 1 µF capacitors: `C87` at `U2`, `C88` and `C89` at `U3`.
