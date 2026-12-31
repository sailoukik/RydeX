# System Architecture (`Radxa Zero 3W` + `TFP401A` + `ESP32-C3`)

## 1. High-Level Block Diagram

```text
[XPulse Switched +12V]
          │
  (3A Fuse + SMCJ18CA TVS + Reverse-Polarity FET)
          │
   [LMR33630 12V→5V 3A] ──┬──────────────────────────► [TPS2121 5V Mux]   (proposed, see
                          ▼                                ▲      │        power-budget.md §4)
                   [BQ24075 Charger] ─► [2000mAh LiPo] ─► [TPS61235P Boost]
                                                                  │
                                    ┌──────── 5V_SYS ─────────────┘
         ┌──────────────────────────┼──────────────────────────┐
         ▼                          ▼                          ▼
[TPS61165 LED Boost]     [Load Switch (TPS22965)]      [MP2162 3.3V 2A Buck]
(5V→12V @ 100mA, PWM)               │                          │
         │                          ▼                          ├──► [TFP401A HDMI→RGB]
         │                 [Radxa Zero 3W (2/4GB)]             ├──► [ESP32-C3 Supervisor]
         │                  ├── Micro-HDMI ────────────────────┘      ├── 12V_IGN_SENSE
         │                  ├── MIPI-CSI ──► [1080p Dashcam]          ├── SHUTDOWN_REQ / ALIVE
         │                  ├── UART4 ──────► [u-blox MAX-M10S]      ├── VEML7700 + BL_PWM
         │                  ├── BT/Wi-Fi ──► [Helmet Voice/OBD/TPMS]  ├── 4x Thumb Pod Btns
         │                  └── UART/I2C ◄────────────────────────────┤── BMI270 / MMC5603 / BME280
         ▼                                                            └── Piezo Buzzer
[DWIN LI80480C050HA9098] ◄── (40-pin 0.5mm FPC RGB888 from TFP401A)
(5.0" 800x480 900-nit IPS)
```

---

## 2. Responsibility Split (Why Dual-Brain Works Best on a Motorcycle)

### A. Main Compute: **Radxa Zero 3W (2 GB or 4 GB RAM, RK3566)**
* **Phone-Free Offline Navigation:** Runs **Organic Maps** / **Navit** (or `MapLibre` + offline `Valhalla`/`OSRM`) with full India vector maps on microSD—offline address/POI search (fuel pumps, hospitals, cafes), turn-by-turn routing, and automatic rerouting with zero phone or cellular dependency.
* **Display Output:** Drives **800×480 @ 60 Hz** via Micro-HDMI → onboard **`TFP401APZP`** → 40-pin 24-bit RGB FPC (no GPIO-pin starvation, unlike Pi DPI!).
* **Dashcam:** 22-pin **MIPI-CSI** connects to a compact front camera peeking under the 35 mm sun hood for continuous 1080p loop recording + IMU-triggered crash-clip locking.
* **Bluetooth Audio & Telemetry:** Streams spoken turn-by-turn directions to your helmet Bluetooth intercom (`Cardo`/`Sena`/`BluArmor`/TWS) and polls BLE OBD-II + BLE TPMS sensors.

### B. Bike Supervisor MCU: **ESP32-C3-MINI-1**
* **Clean Key-Off Shutdown (SD Card Protection):** Motorcycles cut 12V abruptly when you turn the key off. The `ESP32-C3` monitors `12V_IGN_SENSE`, buffers short stops (traffic lights/fueling) on the 2000 mAh LiPo, and when the parked timeout expires, signals `SHUTDOWN_REQ` to Linux, waits for `SYS_ALIVE` to drop (or 20 s max), and cuts the `TPS22965` 5V load switch cleanly.
* **Instant Day/Night Backlight Control:** Reads `VEML7700` ambient lux and drives `TPS61165` (`20 kHz` PWM) immediately on boot so the 900-nit screen never blinds you at night.
* **Glove-Friendly Thumb Pod & Park-Sentry:** Debounces the 4 left-grip handlebar buttons (forwarding events to Radxa over UART/USB-HID) and, if park-sentry is armed, sleeps on LiPo power when parked to sound the piezo buzzer if `BMI270` detects tamper/lift-off.

---

## 3. Key Signal & Bus Map on the Custom Carrier PCB

| Interface | Connected Devices | Notes |
| :--- | :--- | :--- |
| **Micro-HDMI → `TFP401A`** | Radxa HDMI → `TFP401APZP` → 40-pin FPC (`LI80480C050HA9098`) | `TFP401A` runs 24-bit `RGB888` directly to `ST7262` panel; `EDID` EEPROM (or Radxa DRM mode) forces `800×480@60Hz` |
| **UART4 (Radxa pins 16/18)** | `u-blox MAX-M10S` GNSS (5–10 Hz) | Top ceramic patch antenna isolated from HDMI/switching noise |
| **Shared I2C (400 kHz)** | `BMI270` (IMU), `MMC5603NJ` (Compass), `BME280` (Baro), `VEML7700` (Lux) | Polled by `ESP32-C3` and bridged to Radxa (`gpsd` / telemetry daemon) |
| **UART Handshake** | `ESP32-C3` ↔ `Radxa Zero 3W` (`UART5`, pins 32/33) | Sends button events, ignition state, battery %, IMU lean/crash events, shutdown ACK |
| **Power Control GPIOs** | `12V_IGN_SENSE`, `RADXA_5V_EN`, `SHUTDOWN_REQ`, `SYS_ALIVE` | Hardware watchdog + clean Linux poweroff sequencing |
