# Bill of Materials (Stage 1 Target — `Radxa Zero 3W` Carrier PCB)

> **Status:** Display (`LI80480C050HA9098`) and Brain (`Radxa Zero 3W` + `ESP32-C3`) **LOCKED**. Exact passives and LCSC part numbers (`Cxxxxx`) are assigned during Stage 1 `atopile`/KiCad capture.

| Category | Component / MPN | Package / Form | Purpose | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Main SBC [LOCKED]** | **Radxa Zero 3W (2 GB or 4 GB RAM)** | `65×30 mm` SBC (40-pin + Micro-HDMI + CSI) | Offline Linux maps (`Organic Maps`/`Navit`), 1080p dashcam, helmet BT audio | In stock in India (~₹3,700–₹5,060 on Hubtronics/Evelta) |
| **HDMI→RGB [LOCKED]** | **TI `TFP401AIPZPRQ1`** (`C32710523`, automotive, −40–85 °C; about $13 against $6 for `TFP401APZPR`, which also fits) | HTQFP-100 (PowerPAD) | Converts Radxa HDMI (`800×480@60`) to 24-bit RGB | Must solder bottom thermal pad to GND via array |
| **Supervisor MCU [LOCKED]** | **Espressif `ESP32-C3-MINI-1-N4`** | SMD Module | 12V ignition FSM, safe Linux shutdown, backlight PWM, thumb pod, park-sentry | 4 MB flash, tiny footprint, native USB-serial |
| **Display [LOCKED]** | **DWIN `LI80480C050HA9098`** (`PRT-ULB-015`, Non-Touch) | 40-pin 0.5 mm FPC | 5.0" `800×480` **900-nit** IPS TFT (`ST7262`) | **~₹2,000 incl. GST** (Partsly/Hubtronics/IndiaMART); Backlight `12V @ 100mA` |
| **Backlight Boost** | **TI `TPS61165`** | WSON-6 / SOT-23-6 | Constant-current LED boost (`5V → 12V @ 100 mA`) | $R_{SET} = 2.0\,\Omega$, `20 kHz` PWM from `ESP32-C3` |
| **12V→5V Buck** | **TI `LMR33630`** | HSOIC-8 | Automotive 36V-rated `5V @ 3A` step-down | `LMR33630ADDAR` (`C841384`), 400 kHz. 38V absolute maximum input |
| **Surge Clamp** | **`SMCJ18CA`** (`C438205`) | SMC | Clamps 12V spikes at 29.2V | Replaces `SMBJ24A` (38.9V, too high) |
| **Reverse-Polarity FET** | **`AO4421`** (`C33484`) | SOIC-8 | 60V P-MOSFET + 12V gate zener | Sees up to ~44V in a negative surge |
| **LiPo Charger** | **TI `BQ24075`** | QFN-16 | 0.4A LiPo charging | `C15464`. Charge only; `OUT` unused |
| **5V Power Mux** | **TI `TPS2121RUXR`** (`C485916`) | VQFN-HR-12 | Switches 5V between bike and battery in ~5 µs | Keeps ride load out of the charger |
| **SBC Power Gate** | **TI `TPS22965`** (or `AP22811` / P-MOSFET) | WSON-8 / SOT-23 | Cuts Radxa 5V rail completely after `poweroff` | Controlled by `ESP32-C3` (`RADXA_5V_EN`) |
| **Charge Source Mux** | **TI `TPS2121RUXR`** (`C485916`), second unit | VQFN-HR-12 | Picks bike or USB-C 5V for the charger | Lets a USB solar panel or power bank charge the LiPo |
| **Power Button** | Waterproof momentary switch + `BAT54C` | Panel mount | Starts RydeX from the LiPo without the bike | Part not chosen yet |
| **5V Boost** | **TI `TPS61235PRWLR`** (`C544673`) | VQFN-9 | Holds 5.1V from the LiPo after key-off | See `docs/power-budget.md` §4 |
| **3.3V Display/GNSS Switch** | **TI `TPS22918DBVR`** (`C131941`) | SOT-23-6 | Turns off `TFP401A`, panel logic and GNSS with the Radxa | `TFP401A` draws up to 10 mA even in power-down |
| **GNSS Backup LDO** | **`XC6206P302MR`** (`C5148691`) | SOT-23 | 3.0V always-on for `V_BCKP` | Faster GPS fix at key-on |
| **3.3V Buck** | **TI `TLV62569DBVR`** (`C141836`) | SOT-23-5 | `3.3V @ 2A` rail | Replaces `MP2162`, whose datasheet could not be obtained to check its pins; also far better stocked |
| **Backup Battery** | **1S 3.7V 2000 mAh LiPo** (w/ NTC + PCM) | Pouch w/ JST-XH (3A) | Powers safe Linux shutdown + short stops | Pack and PCM ≥4A continuous; hot-charge rated; away from buck inductors |
| **GNSS** | **u-blox `MAX-M10S`** (`C4153167`) + **active** 3.3V ceramic patch antenna (part not chosen, e.g. INPAQ `B3G02G-S3-XX-A` from u-blox's list) | Module / SMD + `u.FL` | Multi-constellation 5–10 Hz GPS/Galileo/BeiDou | Top patch on sun-hood roof away from HDMI EMI |
| **Sensors** | `BMI270` (IMU), `MMC5603NJ` (Mag), `BME280` (Baro), `VEML7700` (Lux) | SMD (I2C) | Lean/crash detect, stationary heading, elevation, auto-dimming | Shared 400 kHz I2C bus |
| **Dashcam (Optional)** | **22-pin FPC CSI Camera** (e.g., IMX219 / OV5647) | Module | 1080p loop dashcam + crash-lock clips | Plugs directly into Radxa Zero 3W CSI port |
| **Storage & I/O** | MicroSD (Radxa OS + India maps), Sealed 5V piezo buzzer (part not chosen), 5-pin thumb-pod connector | SMD + JST-GH (`C189896` pod, `C189893` buzzer) | Offline India vector maps + dashcam video + alerts | All wire harnesses must use locking connectors |
