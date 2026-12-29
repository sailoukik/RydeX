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

## 3. Software & Phone Integration Architecture (Important Tradeoff)

An **ESP32-S3 cannot run the native Google Maps app or decode H.264 Android Auto video streams** for full phone-screen mirroring. Choose the compute path that matches what you expect to see on the 5.0" 900-nit display:

### Path A — ESP32-S3 (Instant-On Custom Dash: Color OSM Map + GMaps Turn Banner)
1. **What you see on screen:**
   * A **real, full-color 2D moving map** (OpenStreetMap tiles from microSD) showing roads, streets, towns, rivers, trails, your live GPS arrow, your `.gpx` route line, and **all your exported Google Maps Saved Places** (`.kml`/`.json` via Google Takeout).
   * A bold **Google Maps turn-by-turn banner** at the top (`250 m ↱ NH-48`, ETA) streamed over BLE from your Android phone's `NotificationListenerService`.
2. **Pros:** <1 s boot time, ultra-low power, rock-solid RTOS reliability, single custom ESP32-S3 carrier PCB.
3. **Cons:** Map visuals are OpenStreetMap style (no live Google traffic red/yellow lines or satellite view on the dash).

### Path B — Linux SBC Carrier (e.g., Raspberry Pi Zero 2W / CM4 / Radxa Zero) for True Android Auto / Phone Mirroring
1. **What you see on screen:** **100% real Google Maps / Android Auto** (live traffic, satellite view, Google voice search, exact phone UI) streamed from your Android phone via OpenAuto/Android Auto headunit or `scrcpy`.
2. **Pros:** Identical Google Maps experience to a phone/CarPlay unit on your 900-nit 5.0" display.
3. **Cons:** ~10–18 s Linux boot time, higher power draw (~2–4 W), needs clean shutdown logic on key-off, and uses DPI-to-RGB on a Pi GPIO header (with a custom carrier PCB for 12V power, backlight boost, GPS, IMU, and buttons).

### Shared Audio, Calls & XPulse Extras
* **Music Control:** Native **BLE HID Consumer Control** (`Play/Pause`, `Next`, `Prev`, `Vol+`, `Vol-`) works on Spotify/YT Music without extra apps.
* **Calls:** Android companion sends incoming Caller ID over BLE and triggers `TelecomManager` Answer/Reject via thumb pod; voice stays on helmet Bluetooth intercom.
* **XPulse Extras:** BLE TPMS valve-cap PSI, BLE OBD-II (RPM/temp/voltage), IMU lean/gradient + Crash-SOS SMS.
