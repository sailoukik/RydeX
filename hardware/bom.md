# Bill of Materials (Core Architecture — Stage 0 Target)

> **Status:** **Display LOCKED** (`LI80480C050HA9098`, 900 nits non-touch). Compute controller is pending final confirmation between ESP32-S3 (offline OSM color map + GMaps turn banner) vs Linux SBC (if full Android Auto / Google Maps mirroring is required).

| Category | Component / MPN | Package / Form | Purpose | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **MCU** | **ESP32-S3-WROOM-1-N16R8** *(Pending Path A vs B check)* | Module (16MB/8MB PSRAM) | Main controller, LVGL RGB DMA, BLE 5.0, Wi-Fi | Respect GPIO 33–37 Octal PSRAM lockouts |
| **Display [LOCKED]** | **DWIN `LI80480C050HA9098`** (SKU `PRT-ULB-015`, Non-Touch) — 5.0" 800×480 900-nit IPS TFT (`ST7262`) | 40-pin 0.5 mm FPC (Parallel RGB) | Sunlight-readable primary display (**~₹2,000 incl. GST** on Partsly.in / Hubtronics.in / IndiaMART) | **LOCKED.** Non-touch (rain/glove-proof); Backlight: **12.0 V @ 100 mA** (~1.2 W, 20 LEDs); verify exact physical sheet on arrival |
| **Backlight Boost** | **TI TPS61165** | WSON-6 / SOT-23-6 | Constant-current LED boost (`5V → 12V @ 100 mA`) + PWM dimming | Set $R_{SET} = 2.0\,\Omega$ for 100 mA (`0.2V / I_LED`) — verify exact `I_f` on received panel |
| **12V→5V Buck** | **TI LMR33630** (or TPS54302) | HSOIC-8 / SOT-23-6 | Automotive 36V-rated 5V 3A regulator | Fed via 3A fuse + reverse FET + `SMBJ24A` TVS |
| **Power-Path PMIC** | **TI BQ24075** | QFN-16 | Seamless 5V/USB ↔ LiPo power-path + charging | Capped charge current (~300–500 mA) |
| **3.3V Buck** | **MPS MP2162** | QFN-8 / SOT-583 | High-efficiency 3.3V 2A logic rail | Powers ESP32-S3, GNSS, sensors, SD |
| **Backup Battery** | **1S 3.7V 1800–2000 mAh LiPo** (w/ NTC + protection) | Pouch w/ JST-PH | Keeps RydeX alive at key-off stops | Thermal adhesive away from TPS61165/buck |
| **GNSS** | **u-blox MAX-M10S** + top ceramic patch (or Matek M10 module) | Module + external/top patch | Fast multi-constellation GPS/Galileo/BeiDou | Keep antenna top-facing away from LCD EMI |
| **6-Axis IMU** | **Bosch BMI270** (or ST LSM6DS3TR-C) | LGA-14 | Park/wake motion, lean angle, crash detection | Shared 400 kHz I2C bus |
| **Magnetometer** | **MEMSIC MMC5603NJ** (or QMC5883L) | WLCSP / QFN | True heading when stopped at signals | Keep away from high-current buck inductors |
| **Barometer** | **Bosch BME280** | LGA-8 | Elevation gain, trail gradient %, ambient temp | Shared I2C bus |
| **Light Sensor** | **Vishay VEML7700** | SMD-4 | Ambient lux reading for auto-dimming | Windowed on front bezel / sun hood |
| **Storage** | **Locking / Hinged microSD Socket** | SMD | Offline OSM color tiles, GPX, KML Saved Pins | Hinged or lockable to resist trail vibration |
| **I/O Expander** | **TI TCA9534** (optional/likely) | TSSOP-16 / QFN | Frees ESP32 GPIOs for LCD DISP/RST, aux trigger | Shared I2C bus |
| **Bench USB-C** | **16-pin USB-C Receptacle** + 5.1k CC resistors + ESD (`USBLC6-2SC6`) | SMD | Firmware flashing & bench testing | Connects to ESP32-S3 native USB (`GPIO 19/20`) |
| **Protection & Audio** | `SMBJ24A` TVS, `USBLC6-2SC6` ESD, Piezo Buzzer + NPN driver | SMD | Automotive surge + ESD on buttons/USB + alerts | Turn chimes & Crash-SOS countdown |
