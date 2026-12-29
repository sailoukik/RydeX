# RydeX

> **RydeX** (*Ride + Exploration*) is an open-source, sunlight-readable motorcycle GPS navigator, trail telemetry unit, and Android riding companion built specifically for the **2026 Hero XPulse 200 4V (Industrial Grey)**. Every stage—from power-rail engineering and custom PCB layout to firmware, Android companion app, and weatherproof rally-tower enclosure—is documented from first principles.

## Why

Riding an ADV dual-sport like the XPulse 200 4V in harsh afternoon sun and rough off-road vibration exposes two problems with standard phone mounts:
1. Handlebar vibration damages smartphone camera OIS modules.
2. Phones overheat, wash out in noon glare, and drain fast on trails.

**RydeX** solves this by keeping your phone safe in your jacket pocket or tank bag while putting a rugged, bike-powered **5.0-inch 1000-nit** display with offline trail maps, Google Maps turn-by-turn cues, music/call controls, and XPulse telemetry right above the instrument cluster.

## Target Vehicle & Key Specs

* **Motorcycle:** 2026 Hero XPulse 200 4V (Industrial Grey)
* **Power Input:** Ignition-switched **12V** accessory rail (with automotive surge/reverse-polarity protection + onboard 36V-rated 12V→5V 3A buck) + internal backup LiPo for engine-off stops
* **Display:** **5.0" 800×480 1000-nit IPS TFT** (40-pin Parallel RGB) + 35 mm deep sun hood + matte anti-glare film
* **Compute:** **ESP32-S3-WROOM-1-N16R8** (16 MB Flash, 8 MB Octal PSRAM)
* **Positioning & Sensors:** u-blox M10 GNSS, 6-axis IMU (BMI270), 3-axis magnetometer (MMC5603NJ), barometer (BME280), ambient light sensor (VEML7700)
* **Phone Integration (Android):**
  * Live Google Maps turn-by-turn cues & caller ID/answer via Android BLE Companion
  * Native Spotify / YouTube Music control via BLE HID Media Keys
  * Offline OpenStreetMap color tiles + exported Google Maps Saved Places (`.kml`/`.json`) on microSD

## Goals

* [ ] Lock down system architecture, power budget, and component selection
* [ ] Design and verify custom 4-layer PCB in KiCad / atopile (JLCPCB PCBA ready)
* [ ] Build breadboard/dev-kit bench prototype (ESP32-S3 + 5" RGB LCD + M10 GPS)
* [ ] Implement LVGL UI, offline OSM/GPX map renderer, and BLE HID media control
* [ ] Build lightweight Android Companion app (Google Maps notifications + Call control + GPX sync)
* [ ] Design 3D-printed ASA rally-tower enclosure + sun hood + left-grip thumb remote pod
* [ ] Bench-test automotive 12V surge protection, thermals, and waterproof sealing
* [ ] Field-test on the XPulse 200 4V (highway + trail)

## Roadmap

* **Stage 0 — Architecture & Specs:** Requirements, cockpit fitment, power protection, BOM, and repo setup
* **Stage 1 — Schematic & Custom PCB:** KiCad/atopile schematic capture, 4-layer RF/RGB layout, DRC, and JLCPCB PCBA order
* **Stage 2 — Bench Bring-Up & Firmware:** Board power-on, LVGL display driver, GNSS/IMU bring-up, offline map tiles
* **Stage 3 — Android Companion & Bike Integration:** Google Maps turn relay, call control, OBD-II / BLE TPMS, switched 12V tap
* **Stage 4 — Enclosure & Trail Validation:** ASA 3D-printed Industrial Grey housing, sun hood, thumb pod, and field testing

## Repository Structure

```text
RydeX/
├── README.md
├── docs/
│   ├── architecture.md       # System block diagram, ESP32-S3 pin budget, software stack
│   ├── power-budget.md       # 12V motorcycle transient protection & 5V/3.3V power tree
│   ├── bike-integration.md   # XPulse 200 4V cockpit mount, 12V tap & thumb remote pod
│   └── devlog.md             # Chronological engineering log of every decision & test
├── hardware/
│   ├── bom.md                # Core parts list & LCSC/supplier targets
│   └── schematic-notes.md    # KiCad / atopile design rules, RF keepouts & checklist
├── firmware/
│   └── README.md             # ESP-IDF / LVGL firmware architecture & module plan
├── companion/
│   └── README.md             # Android BLE companion app design (GMaps, calls, GPX sync)
├── enclosure/
│   └── README.md             # ASA housing, 35 mm sun hood, 22 mm crossbar mount & thumb pod
└── images/                   # Renders, wiring photos, field-test shots
```
