# RydeX — Complete Session Handoff for Claude

Use this document (together with `CLAUDE.md` at the repo root) to continue seamlessly on **RydeX** without re-explaining prior decisions.

---

## 1. User Goals & Preferences
* **Bike:** **2026 Hero XPulse 200 4V (Industrial Grey)** — harsh afternoon Indian sunlight, single-cylinder off-road vibration, dust/monsoon rain.
* **Project Name:** **RydeX** (*Ride + Exploration*) — GitHub repo `https://github.com/sailoukik/RydeX` (local path `/home/loukik/Projects/RydeX`, **SHA-256** git object format).
* **Input Preference:** **No touchscreen** (avoids rain/glove false touches and saves cost). Uses a **left-grip 4-button thumb remote pod** while riding, plus offline on-device search/routing or phone push when parked.
* **Phone Independence:** Must **completely replace Google Maps on the phone**—must keep navigating, searching POIs, and recalculating turn-by-turn routes even if the user's Android phone shuts down or has zero cell signal.
* **Budget & Ordering Rule:** Display budget target **≤ ₹4,000 INR**. Complete **all free work first** (PCB schematic/layout, firmware, Linux UI/map simulator, 3D enclosure CAD) before ordering parts.

---

## 2. Key Engineering Tradeoffs Already Resolved
1. **Screen Size & Power (`5.0"` + Switched `12V` vs `4.3"` + Stock `1A` USB):**
   * Hero XPulse 200 4V's stock console USB port is **5V / 1A (5W)**.
   * A 5.0" high-brightness IPS + compute brain exceeds 5W, so we chose **5.0"** powered from an **ignition-switched +12V accessory wire** through an onboard `LMR33630` (`12V→5V 3A`, `15W`) buck + `3A` fuse + reverse-polarity FET + `SMCJ18CA` TVS + `BQ24075` 1S 2000 mAh LiPo backup.
2. **Display Selection (`DWIN LI80480C050HA9098`):**
   * Selected Indian-sourced **DWIN `LI80480C050HA9098`** (5.0" `800×480` **900-nit** non-touch IPS, `ST7262`, 40-pin 0.5 mm FPC, backlight `12.0V @ 100 mA`, ~₹2,000 incl. GST on Partsly.in `PRT-ULB-015` / Hubtronics / IndiaMART) over eBay `ER-TFT050-6` (only 450 nits and higher landed import cost).
   * *Note:* Always confirm the exact physical datasheet/pinout of the delivered panel before sending Gerbers to JLCPCB.
3. **Compute Brain (`Radxa Zero 3W` + `TFP401A` + `ESP32-C3`):**
   * **Rejected ESP32-S3 alone:** Cannot run full offline India routing/POI search or Android Auto when the phone dies.
   * **Rejected Pi Zero 2W alone:** Only 512 MB RAM (too tight for Organic Maps + 1080p dashcam) and DPI consumes `GPIO 0–19`.
   * **Selected `Radxa Zero 3W` (2 GB / 4 GB, RK3566):** In stock in India (~₹3,700–₹5,060), compact `65×30 mm`, drives **800×480@60Hz** via Micro-HDMI → onboard **`TFP401APZPR`** → 40-pin RGB FPC (keeping all GPIO/UART/I2C/CSI free), runs offline India maps + 1080p CSI loop dashcam + helmet Bluetooth voice prompts.
   * **Paired with `ESP32-C3-MINI-1-N4`:** Handles `<0.5s` boot, `12V_IGN_SENSE`, `120s` LiPo traffic-stop grace window, clean `SHUTDOWN_REQ` / `SYS_ALIVE` Linux `poweroff` handshake (preventing SD corruption), `VEML7700` `20 kHz` PWM auto-dimming, thumb-pod buttons, and park-sentry tamper alarm.

---

## 3. Current Repo State (Verified Working)
* **Local tools installed (`~/.local/bin`):** `ato 0.15.9`, `easyeda2kicad v0.8.0`, `pio 6.2.0`, `PySide6`, `PyQt6`, `PIL`, `gcc`, `cmake`, `sdl2`. (`kicad` and `gh` not yet installed—`/home` has ~121 GB free, `/` has ~5.4 GB free.)
* **`firmware/supervisor-esp32c3/`:** Compiles cleanly with `pio run` (0 errors; 4.8% RAM, 26.7% Flash).
* **`firmware/sbc-linux/rydex_sim.py`:** Verified `800×480` PySide6 HUD simulator (previews in `images/sim_map_preview.png` and `images/sim_telemetry_preview.png`).
* **`enclosure/`:** Parametric OpenSCAD files `rydex_housing.scad` & `thumb_pod.scad`.
* **`hardware/rydex-carrier/elec/lib/`:** Downloaded KiCad symbols, footprints, and `.step` 3D models for:
  * `ESP32-C3-MINI-1-N4` (`C2838502`), `TFP401APZPR` (`C962083`), `TPS22965DSGR` (`C122837`), `USBLC6-2SC6` (`C2827654`), `AT24C02` (`C688857`), `BMI270` (`C2836813`), `MMC5603NJ` (`C404328`), `BME280` (`C92489`), `VEML7700-TT` (`C1850416`).
  * **Still needed:** `LMR33630`, `BQ24075`, `TLV62569`, `TPS61165`, `SMCJ18CA`, `MAX-M10S`, `TCA9534`, 16-pin USB-C (`C165948`), Micro-HDMI, Radxa 40-pin header, and 40-pin 0.5 mm FPC (`C7502666`). *(EasyEDA rate-limited after rapid requests earlier—fetch cleanly in small spaced batches or use KiCad standard libraries.)*

---

## 4. Suggested First Prompt for Claude
> "Read `CLAUDE.md` and `docs/HANDOFF.md` in `/home/loukik/Projects/RydeX`. Remember we are doing all zero-cost work (PCB schematic/layout, firmware, Linux map HUD, OpenSCAD enclosure) before buying parts. Let's pick up from the Immediate Next Tasks in `CLAUDE.md`."
