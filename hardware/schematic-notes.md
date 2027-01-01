# Hardware & PCB Design Notes (Stage 1 Reference)

## 1. AI-Assisted Design Workflow
* **Schematic Capture:** `atopile` (`0.2.69`) → compiles directly to `KiCad` (`kicad` / `kicad-cli`) with LCSC/JLCPCB footprints.
* **Assembly Target:** **JLCPCB 4-Layer PCBA** (`JLC04161H-7628` impedance-controlled stackup, ENIG or Lead-Free HASL).
* **Layer Stackup:**
  * **L1 (Top):** Components, `TFP401APZP`, `ESP32-C3`, 40-pin FPC, Power stage, Radxa 40-pin socket
  * **L2:** Solid unbroken **GND** plane (mandatory reference for HDMI differential pairs & RGB traces)
  * **L3:** **Power planes** (`3V3`, `5V`, `12V_PROT`) + slow control routing
  * **L4 (Bottom):** Secondary routing + **GND** pour

> Power tree, resistor values and the parts behind them: `docs/power-budget.md` §4 (approved).

## 2. Critical Layout Rules

1. **HDMI Differential Pairs (`Radxa Micro-HDMI → TFP401APZP`):**
   * Route `TMDS_D[0..2]` and `TMDS_CLK` as **100 Ω differential pairs** over the solid L2 GND plane, intra-pair length matched within `0.15 mm` (`~6 mil`), minimal vias, and `ESD` protection (`TPD4E05U06` or `USBLC6-4SC6`) right at the HDMI entry.
   * Keep the `TFP401A` input bridge as close as possible to the Radxa HDMI entry (short flex/jumper or direct board-edge plug).
   * Route `GNSS_RF` (`U22` pin 11 to `J10`) as a short `50 Ω` trace, with `L5` right beside it.
2. **`TFP401APZP` Thermal Pad & RGB Traces:**
   * Solder the `HTQFP-100` PowerPAD directly to a `GND` pad with a `4×4` or `5×5` via array into L2/L4 GND planes.
   * Route the 24-bit `RGB888` + `PCLK` + `HSYNC`/`VSYNC`/`DE` lines cleanly to the 40-pin 0.5 mm FPC connector with `22 Ω` series damping on `PCLK` to minimize harmonic interference near GPS L1 (`1575.42 MHz`).
3. **24-bit FPC Pinout (`DWIN LI80480C050HA9098`):**
   * `TFP401APZP` outputs full 24-bit `RGB888`, matching the panel's `R0–R7`, `G0–G7`, `B0–B7` pins 1:1 (leave touch pins `37–40` unconnected).
   * All 40 pins and the backlight rating (12V, 100 mA) match the DWIN datasheet. Still check the physical panel, including which way its cable faces, before ordering PCBs.
   * **Heat limits:** the panel is rated for 10–60 °C in use and `TFP401A` for 0–70 °C ambient. Direct sun on a parked or slow-moving bike could exceed 60 °C at the panel, so this needs an enclosure decision and a real test. Options, **not decided**, all with the same 120.7×75.8 mm outline and 40-pin order:

     | Panel | Rated use | Picture | Changes needed |
     | :--- | :--- | :--- | :--- |
     | DWIN `LI80480C050HA9098` (current) | 10–60 °C | 900 nits, IPS | None |
     | DWIN `LN80480T050IA9098` | −20–70 °C | 900 nits, TN: only 50° viewing angle from above | None found: same pins, timing and 12V 100 mA backlight |
     | Display Visions `EA TFT050-84AINN` | −30–80 °C | 1000 nits, IPS | Backlight is 30V 40 mA: `R30` becomes about `5 Ω`, and `D5` (40V) needs a higher-voltage part |

     For the converter, TI's automotive `TFP401A-Q1` (`TFP401AIPZPRQ1`) is rated −40–85 °C.
4. **ESP32-C3 RF Keepout & GNSS Isolation:**
   * Keep all 4 copper layers clear beneath the `ESP32-C3-MINI-1` PCB antenna edge.
   * Mount the GNSS ceramic patch antenna on the top roof of the ASA enclosure/sun hood via `u.FL` coax away from `LMR33630`, `TPS61165`, and `TFP401A`.
5. **Safe-Shutdown Hardware Interlock:**
   * Add a hardware `100 kΩ` pull-down on `RADXA_5V_EN` so the Radxa 5V rail defaults OFF until `ESP32-C3` confirms valid power/ignition state.
6. **Vibration & Weatherproofing:**
   * Locking connectors (`JST-GH`/`JST-XH` or Deutsch bulkhead) for all off-board wires; mask connectors/SD and apply acrylic/silicone conformal coating.
