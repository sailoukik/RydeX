# Enclosure & Mechanical Design (2026 XPulse 200 4V — Industrial Grey)

## Material & Printing Targets
* **Primary Housing & Sun Hood:** **ASA** (UV-resistant, ~95–100 °C heat deflection—won't warp in parked Indian afternoon sun).
* **Gaskets & Vibration Bushings:** **TPU 95A** (or 2 mm silicone O-ring cord in a machined/printed groove).
* **Color Palette:** Matte Charcoal/Black body + **Industrial Grey** front bezel + Rally Red/Orange thumb-pod button caps.

![Housing](housing.png)

## Parametric CAD Files (OpenSCAD)
* [rydex_housing.scad](rydex_housing.scad) — main unit in three prints: `front` (bezel and 35 mm sun hood), `retainer` (frame for screen and board) and `rear` (shell, AMPS `30×38 mm` M4 mount, GPS antenna box).
* [thumb_pod.scad](thumb_pod.scad) — 22.2 mm left-grip split handlebar clamp with 4 IP67 tactile switch wells.
* `tools/check_fit.sh` makes the STL files and checks that no parts collide. `tools/draw_housing.py` draws the picture.

## Mechanical Subassemblies
1. **Main Dash Unit:** 154 × 100 mm, 105 mm high with the GPS box, 36 mm deep plus the 35 mm hood. Inside 142 × 88.6 × 29.5 mm.

   **Assembly order.** The screen cable plugs into the back of the board, so the board goes onto the front half before the case is closed:
   1. Melt the brass inserts in: 4× M3 and 4× M2.5 in the front, 5× M2.5 in the retainer, 4× M4 in the rear.
   2. Lay the 0.8 mm foam gasket and the screen into the front. Screw the retainer over it with 4× M2.5.
   3. Trim the pins on the front of the board to 1 mm or less and cover them with polyimide tape. The screen cable lies right against them.
   4. Check pin 1 with a meter, feed the cable through the slot and plug it into `J8`.
   5. Fix the board: M2.5 screws at `H5`, `H6`, `H7`. 11 mm male-female standoffs at `H1`, `H3`, and 11 mm female standoffs with flat-head screws from the front at `H2`, `H4` (fit these two before step 4).
   6. Plug in the Radxa, the HDMI lead and the battery. Strap the battery to the retainer with thin foam under it.
   7. Lay the 2 mm silicone cord in the groove, close the rear shell with 4× M3 screws and sealing washers.

   **Openings in the rear shell:**
   * Left side as the rider sees it: two 12.7 mm holes for PG7 cable glands (12V, thumb pod and buzzer).
   * Bottom: USB-C with a rubber plug, a 12 mm power button and a 4 mm breather with a 12 mm stick-on membrane inside.
   * Back: 10 mm light sensor window, closed with a clear 14 × 1.5 mm disc.

   **Still open:** measure the real screen before printing. The HDMI lead must bend within 36 mm. Heat inside the closed case is not checked. The power button, GPS antenna (25 × 25 mm, up to 8 mm thick) and battery (34 × 50 × 10 mm) are assumed sizes, since those parts are not chosen.
2. **Left-Grip Thumb Remote Pod:**
   * Slim 4-button clamp beside the left clutch/switch cube using IP67 sealed tactile switches (`6×6 mm` or `12×12 mm` with silicone boots) so it works effortlessly in heavy riding gloves.
