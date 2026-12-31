# CLAUDE.md — RydeX Project Context & Engineering Rules

**RydeX** (*Ride + Exploration*) is an open-source, sunlight-readable motorcycle GPS navigator, offline trail computer, dashcam, and telemetry system for the **2026 Hero XPulse 200 4V (Industrial Grey)**.
**Goal:** Completely replace smartphone Google Maps (must work 100% phone-free when the user's phone dies or lacks signal) with offline India maps, on-device routing, telemetry, dashcam, and helmet Bluetooth voice prompts.

---

## 1. Locked Hardware & Architecture Decisions
* **Bike:** 2026 Hero XPulse 200 4V (Industrial Grey). Stock console USB is **5V / 1A (5W)**—insufficient for a 5.0" 900-nit SBC system, so RydeX uses an **ignition-switched +12V accessory tap** (`LMR33630` 36V-rated `12V→5V 3A` buck + `3A` inline fuse + `SMCJ18CA` TVS + `AO4421` reverse-polarity FET + `BQ24075` 1S 2000 mAh LiPo charger + `TPS61235P` 5V boost + `TPS2121` power mux; USB-C/solar can also charge the LiPo).
* **Display [LOCKED]:** **DWIN `LI80480C050HA9098`** (`PRT-ULB-015`, **Non-Touch**), 5.0" `800×480`, **900 nits** IPS, `ST7262` 24-bit Parallel RGB (`40-pin 0.5 mm FPC`), backlight `12.0V @ 100 mA` (~₹2,000 incl. GST in India). Selected over eBay `ER-TFT050-6` (450 nits, higher landed cost).
* **Main Compute [LOCKED]:** **Radxa Zero 3W (2 GB or 4 GB RAM, RK3566)** — in stock in India, compact `65×30 mm`, enough RAM for offline India maps (`Organic Maps` / `Navit`), `1080p` MIPI-CSI loop dashcam, and helmet BT audio.
* **Display Bridge [LOCKED]:** Onboard **TI `TFP401APZPR`** (`HTQFP-100`, HDMI → 24-bit RGB888) + `AT24C02` EDID EEPROM (`800×480@60Hz`).
* **Bike/Power Supervisor [LOCKED]:** Onboard **`ESP32-C3-MINI-1-N4`** — handles `<0.5s` power-up, `12V_IGN_SENSE` (`IO0`), `VBAT_ADC` (`IO1`), `TPS22965` `RADXA_5V_EN` (`IO3`), `SHUTDOWN_REQ` (`IO6`), `SYS_ALIVE` (`IO7`), `VEML7700` auto-brightness `20 kHz` PWM (`IO5` → `TPS61165`), piezo buzzer (`IO4`), and 4-button left-grip thumb pod via I2C expander. Strapping pins (`IO2`, `IO8`, `IO9`) are intentionally kept pulled HIGH at reset (`I2C_SDA`, `I2C_SCL`, `BOOT_BTN`).

---

## 2. Repository Map & Verified Tooling
* **Git Remote:** `git@github.com:sailoukik/RydeX.git` (**Note:** uses **SHA-256** object format on `main`).
* **Key Docs:**
  * `README.md`, `docs/architecture.md`, `docs/power-budget.md`, `docs/bike-integration.md`, `docs/devlog.md`, `docs/HANDOFF.md`
  * `hardware/bom.md`, `hardware/schematic-notes.md`, `hardware/rydex-carrier/docs/pinmap.md`
* **Hardware (`hardware/rydex-carrier/`):**
  * `ato 0.15.9` and `easyeda2kicad v0.8.0` installed at `~/.local/bin/` (note: existing `hardware/rydex-carrier/ato.yaml` was scaffolded with `ato 0.2.69` before upgrading `ato` to `0.15.9`, so migrate `ato.yaml` to `requires-atopile: "0.15.9"` if continuing with `atopile`, or work directly in KiCad).
  * **Already downloaded** in `hardware/rydex-carrier/elec/lib/` (`rydex.kicad_sym`, `rydex.pretty/`, `rydex.3dshapes/`):
    `ESP32-C3-MINI-1-N4` (`C2838502`), `TFP401APZPR` (`C962083`), `TPS22965DSGR` (`C122837`), `USBLC6-2SC6` (`C2827654`), `AT24C02` (`C688857`), `BMI270` (`C2836813`), `MMC5603NJ` (`C404328`), `BME280` (`C92489`), `VEML7700-TT` (`C1850416`). *(Note: `LM5175RHFR` and `STTH1R06A` entries remain in `rydex.kicad_sym` from an unused test fetch and should be ignored/cleaned.)*
* **ESP32-C3 Firmware (`firmware/supervisor-esp32c3/`):**
  * Verified compiles cleanly with `pio run` (`PlatformIO 6.2.0`).
* **Linux HUD Simulator (`firmware/sbc-linux/rydex_sim.py`):**
  * Runnable `800×480` PySide6 HUD with a real offline OSM vector map (Hyderabad region), on-device Valhalla motorcycle routing with rerouting, offline place search, live NMEA GPS input, spoken offline turn prompts (Piper), and ESP32-C3 UART parser. Run with `firmware/sbc-linux/.venv/bin/python`. See `firmware/sbc-linux/README.md`; get the map with `firmware/sbc-linux/tools/fetch_map.sh` (maps are git-ignored).
* **3D Enclosure CAD (`enclosure/`):**
  * Parametric OpenSCAD models: `rydex_housing.scad` (35 mm sun hood, AMPS `30×38 mm`, top GPS pocket) and `thumb_pod.scad` (22.2 mm left-grip 4-button pod).

---

## 3. Working Constraints & Next Tasks
* **System Constraint:** Arch Linux; root `/` has ~5.4 GB free while `/home` has ~121 GB free. Keep user tools/virtualenvs in `/home/loukik`. `kicad` & `gh` are not yet installed via `pacman`.
* **User Constraint:** Do **all zero-cost design/software/CAD work first** before ordering physical parts.
* **Immediate Next Tasks:**
  1. Fetch remaining verified LCSC KiCad parts (`LMR33630`, `BQ24075`, `MP2162`, `TPS61165`, `SMCJ18CA`, `AO4421`, `TPS2121`, `TPS61235P`, `TPS22918`, `XC6206P302MR`, `BAT54C`, `MAX-M10S`, `TCA9534`, `TYPE-C-31-M-12`, `Micro-HDMI`, `2×20` Radxa header, `40-pin 0.5 mm FPC`).
  2. Complete full schematic & 4-layer PCB layout (`hardware/rydex-carrier/elec/layout/default/rydex-carrier.kicad_sch` & `.kicad_pcb`) following `hardware/schematic-notes.md`.
  3. HUD: supervisor-side features (auto-dimming, thumb-pod buttons over UART) and saved places.
  4. Power tree is approved and settled: follow `docs/power-budget.md` §4 exactly for task 2. Supervisor power logic is tested on the PC with `firmware/supervisor-esp32c3/tests/run.sh`.
