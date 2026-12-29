# Power Budget & Motorcycle 12V Protection

## 1. Why Switched 12V (Instead of the Stock 1A USB Port)

The 2026 Hero XPulse 200 4V's console USB socket is rated at **5V / 1A (5W)**.
Because we selected a **5.0" 1000-nit IPS display** for harsh afternoon sunlight visibility, peak system power exceeds 5W:

| Load Component | Typical Current (@ 5V equiv.) | Peak Current (@ 5V equiv.) | Notes |
| :--- | :--- | :--- | :--- |
| 5.0" 1000-nit Backlight (100% afternoon sun) | 550 mA (2.75 W) | 750 mA (3.75 W) | Driven via TPS61165 boost driver |
| ESP32-S3-WROOM-1 (LCD DMA + BLE active) | 120 mA (0.60 W) | 280 mA (1.40 W) | Peaks only if Wi-Fi sync is active |
| u-blox MAX-M10S + Sensors + microSD | 45 mA (0.23 W) | 80 mA (0.40 W) | During SD map tile bursts |
| Backup LiPo Charging (`BQ24075` @ 300 mA) | 300 mA (1.50 W) | 350 mA (1.75 W) | Caps below bike idle load |
| **Total System Draw** | **~1.01 A (~5.1 W)** | **~1.46 A (~7.3 W)** | **Exceeds stock 1A USB port** |

**Design Decision:** Power RydeX from an **ignition-switched +12V accessory wire** (e.g., behind the headlamp cowl) using a rugged automotive buck stage on the PCB (`12V → 5V @ 3A`), leaving the stock USB port free as a backup phone charger.

---

## 2. Motorcycle 12V Transient Protection Stage

A single-cylinder 200cc motorcycle electrical rail is noisy (starter inductive kicks, stator ripple, and potential load dumps). Every 12V input stage must include:

1. **Inline Blade Fuse (3A)** right at the bike harness tap (protects wiring harness against shorts).
2. **Reverse-Polarity Protection:** Low-$R_{DS(on)}$ P-channel MOSFET (or ideal diode / Schottky `SS34`) to survive accidental reversed wiring during install.
3. **Transient Voltage Suppression (TVS):** **SMBJ18A** (or **SMBJ24A** depending on buck max input; `LMR33630` handles up to 36V continuous / 42V abs max, so `SMBJ24A` clamps spikes safely below 39V).
4. **LC Input Filter / Ferrite:** Common-mode / differential choke + 10 µF ceramic (50V X7R) + 47 µF electrolytic bulk cap to absorb ignition noise.

---

## 3. Power Tree Stages

1. **Stage A — Automotive Buck (`12V → 5.0V @ 3A`):**
   * IC: **TI LMR33630** (4.2V–36V input, 3A synchronous buck) or **TPS54302**.
   * Supplies `SYS_5V` and feeds the LiPo power-path charger + USB-C bench-test input (via OR-ing diodes so bench flashing via USB-C never back-feeds the 12V rail).
2. **Stage B — Power-Path Backup Battery (`BQ24075`):**
   * Accepts `5V` from either `LMR33630` or bench `USB-C`.
   * Seamlessly switches to an internal **1S 1800–2000 mAh LiPo** when you turn the ignition key off at fuel stops, railway crossings, or trails.
   * Firmware detects loss of `12V_IGN_SENSE` (via resistor divider to GPIO) and dims backlight / enters deep sleep after a configurable timeout (e.g., 2 minutes) so the backup battery isn't drained overnight.
3. **Stage C — Logic Rail (`5V → 3.3V @ 2A`):**
   * IC: **MPS MP2162** (or TI `TPS62085`) synchronous step-down converter.
   * Powers ESP32-S3, GNSS, sensors, microSD, and LCD logic.
4. **Stage D — Display Backlight Boost (`VSYS → 18–24V LED String`):**
   * IC: **TI TPS61165** constant-current boost driver.
   * Set $R_{SET}$ to match the exact 5.0" panel's datasheet forward current (typically 40–120 mA depending on LED string series/parallel layout) so the LEDs can never be over-driven.
   * Controlled by ESP32-S3 PWM (`20 kHz` to avoid audible coil whine) scaled dynamically by the `VEML7700` ambient light sensor.
