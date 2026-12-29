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
