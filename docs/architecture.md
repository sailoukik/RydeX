# System Architecture

## 1. High-Level Block Diagram

```text
[XPulse Switched +12V]
          │
  (3A Fuse + Reverse-Polarity FET + SMBJ18A TVS)
          │
   [36V->5V 3A Buck] ──► [BQ24075 Power-Path PMIC] ◄──► [2000mAh LiPo Backup]
                                  │
                     ┌────────────┴────────────┐
                     ▼                         ▼
           [TPS61165 LED Boost]         [MP2162 3.3V 2A Buck]
           (PWM Brightness Ctrl)               │
                     │                         ▼
                     ▼                ┌─────────────────┐
           [5.0" 1000-nit IPS] ◄──────┤ ESP32-S3-WROOM  ├──► [microSD (4-bit/SPI)]
           [800x480 RGB565 LCD]       │  (16MB / 8MB    │      (OSM Tiles + KML Pins)
                                      │   Octal PSRAM)  ├──► [u-blox MAX-M10S GNSS]
                                      └────────┬────────┘      (Top Ceramic Patch Ant)
                                               │        ├──► [BMI270 IMU + MMC5603 Mag]
                                               │        ├──► [BME280 Baro + VEML7700 Lux]
                                               │        └──► [Piezo + 4x Thumb Pod Btns]
                                               │
                                        BLE 5.0 / Wi-Fi
                                               │
                      ┌────────────────────────┼────────────────────────┐
                      ▼                        ▼                        ▼
             [Android Companion]        [BLE HID Media]          [BLE Accessories]
             (GMaps Turn Banner         (Native Spotify /        (BLE TPMS Valve Caps +
              + Call ID / Answer)        YT Music Control)        BLE OBD-II Telemetry)
```

---

## 2. MCU Choice & Pin Budget (`ESP32-S3-WROOM-1-N16R8`)

### Why ESP32-S3-WROOM-1-N16R8?
* **8 MB Octal PSRAM:** Essential to hold two 800×480 RGB565 framebuffers (`800 * 480 * 2 = 768 KB` each) plus decoded map tiles and LVGL widgets without tearing.
* **Built-in LCD_CAM Peripheral:** Drives 16-bit parallel RGB (`RGB565`) panels directly via DMA with minimal CPU overhead.
* **⚠️ Important Octal PSRAM GPIO Restriction:** On `N16R8` modules, **GPIO 33, 34, 35, 36, 37** are internally used by Octal Flash/PSRAM and **must NOT be assigned** in the schematic. Also keep **GPIO 19 & 20** dedicated to native USB-C (`D-` / `D+`) for flashing and logs, and respect strapping pins (**GPIO 0, 3, 45, 46**).

### Planned Interface Allocation

* **16-bit Parallel RGB Display (RGB565):**
  * `R[0..4]` (5 pins) + `G[0..5]` (6 pins) + `B[0..4]` (5 pins) = 16 data lines
  * `PCLK`, `HSYNC`, `VSYNC`, `DE` = 4 sync lines
  * `BL_PWM` (1 pin → `TPS61165` CTRL pin)
  * *Subtotal:* **21 GPIOs**
  * *(Note: Verify exact `DISP` / `RESET` tie-off during panel datasheet selection; tie `DISP` high or drive via an I2C I/O expander if pin-constrained.)*
* **Shared I2C Bus (400 kHz, 2 GPIOs: `SDA`, `SCL`):**
  * `BMI270` (6-axis IMU)
  * `MMC5603NJ` (3-axis magnetometer)
  * `BME280` (barometric altitude & temp)
  * `VEML7700` (ambient light sensor for auto-dimming)
  * *(Optional)* `PCA9536` / `TCA9554` 8-bit I2C GPIO expander if we need extra auxiliary outputs/inputs
* **GNSS UART (2 GPIOs: `TX`, `RX`):**
  * `u-blox MAX-M10S` (115200 / 921600 baud, 5–10 Hz UBX binary protocol)
* **microSD Card (`SPI` or 1-bit `SDMMC`, 4 GPIOs: `MOSI`, `MISO`, `SCLK`, `CS`):**
  * Holds pre-rendered offline OSM map tiles, `.gpx` routes, and exported Google Maps `.kml`/`.json` Saved Places.
* **User Inputs & Feedback:**
  * Left-grip thumb pod (via 4-pin waterproof connector + RC hardware debounce + ESD protection): **Up / Down / Select / Back** (can use 3–4 GPIOs, or a resistor-ladder ADC pin + 1 wake GPIO to save pins!)
  * `BUZZER_PWM`: 1 GPIO driving a transistor/piezo buzzer for turn chimes, TPMS puncture alerts, and crash-SOS countdown.
  * `VBAT_ADC`: 1 ADC GPIO with voltage divider (or fuel gauge IC `MAX17048` on I2C).

> **Pin-Count Check:** 21 (LCD) + 2 (USB) + 2 (I2C) + 2 (GPS) + 4 (SD) + 1 (Buzzer) + 4 (Buttons/ADC) = **36 GPIOs**.
> ESP32-S3-WROOM-1-N16R8 exposes **31 usable non-strapping/non-PSRAM GPIOs** (excluding 33–37 and strapping caution pins).
> **Action Item for Stage 1 Schematic:** Use **1-pin resistor-ladder ADC** (with wake-interrupt diode OR) for the 4 thumb-pod buttons OR add an **I2C GPIO expander (`TCA9534`)** for LCD `RESET`/`DISP`, aux-light MOSFET trigger, and non-wake buttons so we stay comfortably within safe, non-strapping GPIOs!

---

## 3. Software & Phone Integration Architecture

1. **Navigation Modes (Dual Mode):**
   * **Phone-Assisted Google Maps Mode:** Android phone runs Google Maps safely in pocket/tank bag. Our companion app's `NotificationListenerService` parses turn-by-turn notifications (maneuver icon, distance, street name, ETA) and streams compact BLE packets to RydeX.
   * **Standalone Offline Trail Mode:** ESP32-S3 renders cached OpenStreetMap color tiles + `.gpx` tracks + Google Takeout Saved Places directly from microSD—zero cellular coverage required.
2. **Audio & Calls:**
   * **Music Control:** ESP32-S3 exposes a standard **BLE HID Consumer Control** profile (`Play/Pause`, `Next`, `Prev`, `Vol+`, `Vol-`). Works natively with Spotify, YouTube Music, and any Android player without a background app.
   * **Calls:** Android companion notifies RydeX of incoming Caller ID over BLE and invokes `TelecomManager` to Answer/Reject via thumb pod; voice audio routes directly to helmet Bluetooth intercom.
3. **XPulse Extras:**
   * **BLE TPMS:** Passive BLE scanner reads external tire-pressure valve sensors.
   * **OBD-II:** Connects to an inexpensive BLE ELM327/OBD2 adapter plugged into the XPulse's diagnostic port for RPM, engine/oil temp, gear/throttle, and voltage.
   * **Crash SOS:** IMU detects >60° tip-over + G-spike + 30 s stillness → 15 s buzzer countdown → BLE triggers Android companion to SMS GPS coordinates.
