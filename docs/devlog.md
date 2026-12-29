# Development Log (Devlog)

---

### 2026-12-29 — Stage 0: Project Kickoff & Architecture Lock
* **Named the project `RydeX`** (*Ride + Exploration*) for the **2026 Hero XPulse 200 4V (Industrial Grey)**.
* **Evaluated XPulse 200 4V cockpit & stock USB:**
  * Confirmed stock USB port behind the instrument cluster is **5V / 1A (5W)**.
  * Evaluated 4.3" vs 5.0" 1000-nit IPS displays: a 5.0" 800×480 1000-nit panel plus ESP32-S3 + GPS exceeds 1A at full afternoon brightness.
  * **Decision:** Selected **5.0" 800×480 1000-nit IPS** powered by an **ignition-switched 12V rail** via an onboard automotive 12V→5V 3A buck + TVS surge protection + `BQ24075` LiPo backup.
* **Defined Android & Phone Integration Strategy:**
  * Native **BLE HID Media Keys** for Spotify/YT Music.
  * Lightweight **Android Companion App** (`NotificationListenerService` + `TelecomManager`) for Google Maps turn-by-turn banners and incoming call ID/accept/reject.
  * **Offline OSM color tiles + Google Takeout Saved Places** on microSD for zero-signal trail navigation.
* **Initialized Git repository** in `/home/loukik/Projects/RydeX` with complete Stage 0 documentation.
* **Next up:**
  1. Finalize exact 5.0" 1000-nit panel datasheet (verify 40-pin FPC pinout & LED backlight voltage/current).
  2. Pick final KiCad / atopile workflow and capture Stage 1 schematic.

---

### 2026-12-29 — Indian Display Sourcing & Non-Touch Input Strategy
* **Found Indian domestic high-brightness 5.0" non-touch RGB display under budget (₹4,000 cap):**
  * Target panel: **`LI80480C050HA9098`** (5.0" 800×480, **900 nits** IPS, non-touch, `ST7262` parallel RGB, 40-pin 0.5 mm FPC, backlight ~12.0 V / 100 mA).
  * Domestic pricing: **~₹2,000 incl. GST** (Partsly.in `PRT-ULB-015`, Hubtronics.in, IndiaMART).
* **Confirmed No-Touch Input Strategy:**
  * Primary riding controls: **Left-grip 4-button thumb pod** (glove-proof, rain-proof).
  * Destination typing / route search: Done on Android phone (voice or keyboard in Google Maps / Companion App) and pushed over BLE to RydeX.
* **Installed `atopile` via `uv`** for code-driven schematic/PCB capture into KiCad.

---

### 2026-12-29 — Display Locked (`LI80480C050HA9098`) & Compute Path Decision
* **Locked Display:** **DWIN `LI80480C050HA9098`** (5.0" 800×480 900-nit non-touch IPS, 40-pin 0.5 mm RGB FPC).
* **Clarified Google Maps Constraint Before Stage 1 PCB:**
  * Documented **Path A (ESP32-S3: full-color OSM map + Google Takeout pins + GMaps turn-by-turn banner)** vs **Path B (Linux SBC: phone-free offline routing)**.

---

### 2026-12-29 — Compute Locked (`Radxa Zero 3W` + `TFP401A` + `ESP32-C3`)
* **Locked Compute Architecture:** Chose **Radxa Zero 3W (2 GB / 4 GB)** + onboard **TI `TFP401APZP`** HDMI-to-RGB bridge + **`ESP32-C3`** power/bike supervisor on one custom 4-layer carrier PCB.
  * Replaces phone Google Maps completely using offline India OpenStreetMap vector routing (`Organic Maps` / `Navit`), works even if the phone dies, and unlocks 1080p CSI dashcam + helmet Bluetooth voice turns.
  * `ESP32-C3` manages `12V` ignition sensing, safe Linux `poweroff` sequencing, `VEML7700` auto-dimming, and thumb-pod inputs.
* **Installed `platformio 6.2.0` (`pio`)** alongside `atopile 0.2.69` (`ato`) in user-space (`/home/loukik/.local/bin`).
* **Pushed repository to GitHub (`git@github.com:sailoukik/RydeX.git`)** using SHA-256 object format.
* **Next up:** Scaffold Stage 1 `atopile` hardware project in `hardware/` and verify `ato build`.
