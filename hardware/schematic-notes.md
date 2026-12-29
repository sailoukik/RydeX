# Hardware & PCB Design Notes (Stage 1 Reference)

## 1. Preferred AI-Assisted Design Workflow
* **Schematic Capture:** `KiCad 8/9` (or code-first with `atopile` → KiCad export) with LCSC/JLCPCB-compatible footprints (`0603` passives where easy, `0402` only where needed around tight QFNs).
* **Assembly Target:** **JLCPCB 4-Layer PCBA** (ENIG or Lead-Free HASL, standard impedance stackup `JLC04161H-7628`).
* **Layer Stackup Plan:**
  * **L1 (Top):** Components, ESP32-S3, Display FPC, Power stage, short signal traces
  * **L2:** Solid unbroken **GND** plane (critical for RGB EMI & RF stability)
  * **L3:** **Power planes** (`3V3`, `5V`, `12V_PROT`) + low-speed signals
  * **L4 (Bottom):** Secondary signal routing + **GND** pour

## 2. Critical Layout Rules (Must-Check Before Ordering)

1. **ESP32-S3 RF Keepout:**
   * Hang the PCB antenna end of the `ESP32-S3-WROOM-1` module off the board edge (or keep a full copper-free keepout across **all 4 layers** beneath the antenna per Espressif's hardware design guidelines).
2. **GNSS Antenna Isolation:**
   * Mount the ceramic patch antenna on the **top roof** of the enclosure / sun hood via a short coaxial pigtail (`u.FL/IPEX`) or dedicated top board, well away from the ESP32-S3 Wi-Fi/BLE antenna and switching regulators (`LMR33630`, `TPS61165`).
3. **Parallel RGB LCD Signal Integrity:**
   * Keep `PCLK` and `RGB[15:0]` traces short, matched in approximate length, and referenced over the unbroken L2 GND plane. Add `22 Ω–33 Ω` series damping resistors on `PCLK` (and optionally data lines) near the ESP32-S3 to suppress EMI that could jam GPS L1 (`1575.42 MHz`)!
4. **Switching Regulator Loops:**
   * Minimize the hot-loop area for `LMR33630` (12V→5V), `MP2162` (5V→3.3V), and `TPS61165` (LED boost). Place input/output ceramic capacitors right next to IC pins.
5. **Connector Locking:**
   * Every wire leaving the PCB (12V power input, thumb-pod cable, external GPS/buzzer) must use **locking connectors** (JST-GH/JST-XH with latch or soldered strain-relieved pads)—never friction-fit DuPont headers.
6. **Conformal Coating:**
   * Mask off USB-C, SD slot, switches, and connectors, and coat the assembled PCB in acrylic/silicone conformal coating (e.g., MG Chemicals 422B) before sealing in the ASA enclosure.
7. **24-bit FPC to 16-bit ESP32-S3 (`RGB565`) Mapping (`LI80480C050HA9098`):**
   * The target 40-pin 0.5 mm FPC exposes 24-bit RGB (`R0..R7`, `G0..G7`, `B0..B7`). When driving in 16-bit `RGB565` from ESP32-S3, connect the MSBs (`R7..R3` ← `ESP_R[4:0]`, `G7..G2` ← `ESP_G[5:0]`, `B7..B3` ← `ESP_B[4:0]`) and tie the unused LSBs (`R2..R0`, `G1..G0`, `B2..B0`) to `GND` (or duplicate MSB bits) per the panel datasheet; leave touch pins `37–40` (`NC` on non-touch) unconnected.
   * **Always verify the exact pinout & `LED_A`/`LED_K` specs on the physical panel's datasheet once it arrives before sending Gerbers.**
