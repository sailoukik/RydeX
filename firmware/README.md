# RydeX Software & Firmware Architecture

RydeX splits software across two layers: the **bare-metal `ESP32-C3` Supervisor** and the **Radxa Zero 3W Linux OS**.

---

## 1. `ESP32-C3` Supervisor Firmware (`firmware/supervisor-esp32c3/`)
Built with **PlatformIO / ESP-IDF**:
* **Power & Ignition FSM:**
  * Monitors `12V_IGN_SENSE`, the power button and battery voltage.
  * Runs from the LiPo without the bike when the power button is held, and shuts down cleanly on a low battery.
  * Test the logic on a PC with `firmware/supervisor-esp32c3/tests/run.sh`.
  * Manages short-stop LiPo grace timer (`120 s`), clean `SHUTDOWN_REQ` → `SYS_ALIVE` Linux poweroff handshake, and `TPS22965` power rail cutoff.
* **Backlight & Light Sensor:**
  * Polls `VEML7700` and drives `TPS61165` (`20 kHz` PWM) immediately on boot for glare-free day/night brightness.
* **Sensors & Thumb Pod:**
  * Polls `BMI270` (lean/crash/park-tamper), `MMC5603NJ` (compass), `BME280` (baro) + 4 left-grip handlebar buttons and streams framed packets to Radxa over UART.
  * Runs low-power **Park-Sentry** mode when armed (triggers piezo buzzer on bike lift-off).

---

## 2. Radxa Zero 3W Linux Stack (`firmware/sbc-linux/`)
Lightweight Armbian / DietPi / Debian minimal image (no bloated desktop):
* **Display Config:** `800×480 @ 60 Hz` KMS/DRM framebuffer output over HDMI → `TFP401A` → `LI80480C050HA9098`.
* **Offline Navigation Engine (Phone-Free):**
  * **Primary UI:** **Organic Maps** (or **Navit** / custom `MapLibre` + `Valhalla`/`OSRM` kiosk shell) loaded with full offline OpenStreetMap India vector maps + Google Takeout Saved Places (`.kml`/`.gpx`).
  * Full offline POI search (fuel pumps, towns, trails), turn-by-turn routing, and automatic rerouting with zero phone or cell data required.
* **Helmet Voice & Media:**
  * Routes spoken turn-by-turn directions (`espeak-ng` / Piper TTS) over Bluetooth A2DP/HFP straight to your helmet intercom.
* **XPulse Telemetry & Dashcam Overlay:**
  * **GStreamer / `libcamera`:** 1080p circular loop dashcam recording to microSD + automatic clip lock on IMU crash/braking event.
  * **Bike Telemetry:** Polls BLE OBD-II (RPM, engine temp, voltage, fault codes) + BLE TPMS PSI + fuel-range / chain-lube counters.
