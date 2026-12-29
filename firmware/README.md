# RydeX Firmware (`ESP-IDF` + `LVGL`)

## Planned Stack
* **Framework:** ESP-IDF v5.x (native `esp_lcd` RGB panel driver + `NimBLE` stack for lowest RAM overhead)
* **Graphics:** **LVGL 9.x** using two `RGB565` framebuffers in **8 MB Octal PSRAM** (`bounce_buffer` / DMA double-buffering)
* **Storage:** FatFS on microSD for:
  * `/maps/<z>/<x>/<y>.png` (or pre-decoded raw RGB565 `.bin` tiles for ultra-fast rendering)
  * `/routes/*.gpx` (trail routes)
  * `/places/saved_pins.json` (converted from Google Takeout Saved Places)

## Core Firmware Modules
1. **`hal_display`:** RGB panel init, `TPS61165` 20 kHz PWM backlight + `VEML7700` auto-brightness curve (day/dusk/night).
2. **`hal_gnss`:** UBX binary parser for `MAX-M10S` (5–10 Hz fix, speed, heading, satellites, HDOP) + trip/ride GPX logger.
3. **`hal_sensors`:** `BMI270` park/motion wake & lean/crash detector, `MMC5603NJ` tilt-compensated compass, `BME280` altitude/gradient.
4. **`ble_manager`:**
   * **BLE HID Consumer Control** server (Play/Pause, Next, Prev, Vol+/Vol-)
   * **Custom GATT Service** for Android Companion (Google Maps turn cues, Caller ID, Call Answer/Reject, SOS trigger)
   * **BLE Central Scanner** (optional) for BLE TPMS valve sensors & BLE OBD-II telemetry
5. **`ui_screens`:**
   * **Ride Map View:** Color map tiles + GPX route + Saved Pins + large top Google Maps Turn-by-Turn overlay banner
   * **Trail Telemetry View:** Speed, compass/heading, lean angle, climb %, elevation, trip stats, TPMS PSI, XPulse RPM/temp
   * **Media & Call Overlay:** Non-intrusive bottom bar / popup for track title, caller ID, and thumb-pod actions
