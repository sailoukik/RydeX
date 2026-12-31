# RydeX

> **RydeX** (*Ride + Exploration*) is an open-source, sunlight-readable motorcycle GPS navigator, offline trail computer, dashcam, and telemetry unit built specifically for the **2026 Hero XPulse 200 4V (Industrial Grey)**. Designed to **fully replace Google Maps on your phone** with phone-free offline routing, a **5.0" 900-nit** display, and custom motorcycle hardware documented from first principles.

## Why

Riding an ADV dual-sport like the XPulse 200 4V in harsh afternoon sun and rough off-road trails exposes three problems with relying on a smartphone:
1. Handlebar vibration damages smartphone camera OIS modules.
2. Phones overheat, wash out in noon glare, and can shut down mid-ride.
3. Google Maps struggles on unmarked Indian forest/mountain trails without cellular coverage.

**RydeX** solves this by putting a standalone, bike-powered Linux navigation + telemetry unit right above the XPulse instrument cluster—leaving your phone safely inside your pocket or tank bag (or completely off!).

## Target Vehicle & Locked Architecture

* **Motorcycle:** 2026 Hero XPulse 200 4V (Industrial Grey)
* **Power Input:** Ignition-switched **12V** accessory rail (`LMR33630` 36V-rated 12V→5V 3A buck + `SMCJ18CA` TVS + reverse-polarity protection) + `BQ24075` 2000 mAh LiPo backup for traffic stops and clean Linux shutdown
* **Display [LOCKED]:** **DWIN `LI80480C050HA9098`** — **5.0" 800×480 900-nit Non-Touch IPS TFT** (40-pin Parallel RGB, `ST7262`) + 35 mm deep sun hood + matte anti-glare film
* **Main Brain [LOCKED]:** **Radxa Zero 3W (2 GB / 4 GB RAM)** running Linux + **Organic Maps / Navit** (100% phone-free offline India maps, POI search, turn-by-turn routing & rerouting) + **1080p MIPI-CSI Dashcam** + Bluetooth helmet voice turns
* **Display Bridge:** Onboard **TI `TFP401APZP`** HDMI-to-24-bit-RGB converter on the custom RydeX carrier PCB
* **Power & Bike Supervisor MCU:** Onboard **`ESP32-C3`** handling 12V ignition sensing, safe Linux `poweroff` sequencing (prevents SD corruption), thumb-pod buttons, `VEML7700` auto-dimming, and low-power park-sentry alarm
* **Positioning & Sensors:** u-blox `MAX-M10S` GNSS (top ceramic patch), `BMI270` 6-axis IMU, `MMC5603NJ` compass, `BME280` barometer, `VEML7700` ambient light sensor, BLE TPMS & XPulse OBD-II telemetry

## Goals

* [x] Lock down system architecture, display (`LI80480C050HA9098`), and compute (`Radxa Zero 3W` + `ESP32-C3`)
* [ ] Scaffold & capture Stage 1 custom 4-layer carrier PCB in `atopile` + `KiCad` (JLCPCB PCBA ready)
* [ ] Validate `TFP401A` → `LI80480C050HA9098` display bring-up and `TPS61165` 12V/100mA backlight on bench
* [ ] Build Linux image with offline India OSM routing (`Organic Maps` / `Navit`), helmet BT audio, and CSI loop dashcam
* [ ] Write `ESP32-C3` supervisor firmware (clean key-off shutdown, auto-dimming, thumb-pod HID/UART, park-sentry)
* [ ] Design 3D-printed ASA rally-tower enclosure + 35 mm sun hood + left-grip 4-button thumb remote pod
* [ ] Field-test on the 2026 XPulse 200 4V (highway, rain, and trails)

## Roadmap

* **Stage 0 — Architecture & Specs:** Cockpit fitment, Indian 900-nit panel sourcing, compute selection, and GitHub setup
* **Stage 1 — Schematic & Custom Carrier PCB:** `atopile`/KiCad capture (`12V` power, `TFP401A`, `ESP32-C3`, Radxa 40-pin header, GPS/IMU), 4-layer layout & JLCPCB PCBA
* **Stage 2 — Bench Bring-Up & OS:** Power tree validation, HDMI→RGB `800×480` bring-up, safe-shutdown handshake, offline India routing
* **Stage 3 — Bike Features & Integration:** Left-grip thumb pod, CSI dashcam, helmet voice prompts, BLE OBD-II/TPMS, switched 12V tap
* **Stage 4 — Enclosure & Trail Validation:** ASA Industrial Grey housing, sun hood, vibration-isolated crossbar mount, field tests
