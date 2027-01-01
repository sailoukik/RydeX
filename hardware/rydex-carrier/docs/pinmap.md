# RydeX Carrier PCB — Complete Verified Pin Map

All pin numbers below match the downloaded KiCad symbols in `hardware/rydex-carrier/elec/lib/rydex.kicad_sym`.

---

## 1. `ESP32-C3-MINI-1-N4` (U11 — `C2838502`)

Strapping pins (`IO2`, `IO8`, `IO9`) are intentionally kept pulled HIGH at boot (`I2C_SDA`, `I2C_SCL`, `BOOT_BTN`) so external pull-downs on power control lines never cause boot-mode glitches.

| Module Pin | ESP32-C3 Signal | RydeX Net Name | Direction / Passive | Function |
| :---: | :--- | :--- | :--- | :--- |
| **1, 2, 11, 14, 36–53** | `GND` | `GND` | Power | Ground + exposed thermal pad |
| **3** | `3V3` | `+3V3` | Power | `100 nF` + `10 µF` decoupling close to pin |
| **8** | `EN` | `ESP_EN` | Input (`10k` PU + `1 µF` to GND) | Power-on reset RC + reset switch |
| **5** | `IO2` *(Strapping)* | `I2C_SDA` | Bidir (`4.7k` PU to `+3V3`) | Shared 400 kHz sensor/expander I2C SDA |
| **22** | `IO8` *(Strapping)* | `I2C_SCL` | Output (`4.7k` PU to `+3V3`) | Shared 400 kHz sensor/expander I2C SCL |
| **23** | `IO9` *(Strapping)* | `ESP_BOOT` | Input (`10k` PU + Tactile to GND) | USB DFU / boot button |
| **12** | `IO0` (`ADC1_0`) | `IGN_12V_ADC` | Analog In (`28.7k / 5.49k`, `10k` series, `100nF`) | Switched `+12V` ignition sense |
| **13** | `IO1` (`ADC1_1`) | `VBAT_ADC` | Analog In (`1M / 1M + 100nF`) | 1S LiPo backup voltage monitor |
| **6** | `IO3` | `RADXA_5V_EN` | Output (`100k` PD to GND) | Enables `TPS22965` (`U_SW`) 5V to Radxa |
| **18** | `IO4` | `BUZZER_PWM` | Output (`10k` PD + NPN/FET) | Turn chimes, TPMS warning, Crash-SOS. Drives a sealed 5V piezo on `J6` |
| **19** | `IO5` | `BL_PWM` | Output (`10k` PD) | `20 kHz` PWM to `TPS61165` CTRL pin |
| **20** | `IO6` | `SHUTDOWN_REQ` | Output (`10k` PD) | Signals Radxa GPIO to run `poweroff` |
| **21** | `IO7` | `SYS_ALIVE` | Input (`10k` PD) | Driven HIGH by Radxa while Linux is up |
| **16** | `IO10` | `EXP_INT` | Input (`10k` PU) | Shared by the I2C expander and IMU. Firmware must set `BMI270` `INT1` to open-drain, active low |
| **26** | `IO18` | `USB_DN` | USB (`USBLC6-2SC6`) | Native USB-C `D-` (bench flashing/logs) |
| **27** | `IO19` | `USB_DP` | USB (`USBLC6-2SC6`) | Native USB-C `D+` (bench flashing/logs) |
| **30** | `RXD0` | `SUP_UART_RX` | Input | From Radxa `UART5_TX_M1` (Pin 32) |
| **31** | `TXD0` | `SUP_UART_TX` | Output | To Radxa `UART5_RX_M1` (Pin 33), `1k` series |

---

## 2. `TFP401AIPZPRQ1` (U18 — `C32710523`) ↔ `DWIN LI80480C050HA9098` (40-pin FPC)

Configured for **1-pixel/clock (`PIXS` = LOW)**, **24-bit RGB888**, **falling/rising `ODCK` (`OCK_INV`)** per `ST7262` timing.

The fitted part is the automotive version, rated −40–85 °C. Its pins and package match `TFP401APZPR` (`C962083`, 0–70 °C), whose symbol and name are used in the drawings.

### Configuration Straps on `TFP401APZPR`

Checked against the TI datasheet (SLDS120H).

* **To `GND`:** pin 1 (`DFO`, clock runs continuously), pin 4 (`PIXS`, 1 pixel per clock)
* **To the converter's 3.3V:** pin 2 (`~PD`), pin 7 (`~STAG`), pin 9 (`~PDO`), pin 99 (`RSVD`, must be high)
* **Pin 3 (`ST`):** `JP2`, joined to `GND` as made (low drive strength, less noise near GPS). Move it if the picture is unstable
* **Pin 100 (`OCK_INV`):** `JP1`, joined high as made (data valid on the rising clock edge). The panel datasheet does not state its clock edge, so check this at bring-up
* **Pin 96 (`EXT_RES`):** open. TI says a resistor here has no effect
* **Pin 8 (`SCDT`):** HIGH while a picture arrives. Goes to the I2C expander, and through `1k` to the panel's `DISP`
* `DVDD`, `OVDD`, `AVDD` and `PVDD` each have their own ferrite bead from `3V3_SW`

### HDMI input

* `J7` is a micro-HDMI socket. A short micro-HDMI to micro-HDMI cable runs to the Radxa.
* `AT24C02` (`0x50`) holds the screen ID (EDID) and is powered by the Radxa's HDMI 5V. It is write-protected; bridge `JP3` only while programming it. The ID data itself is not written yet.

### Panel timing and power order (DWIN datasheet)

* **800×480 at 60 Hz:** clock 33.3 MHz (26.4–46.1), line 1056 clocks, frame 525 lines, front porch 210 clocks / 22 lines, sync pulse 36 clocks / 4 lines, both syncs negative.
* **Turning on:** 3.3V, then at least 10 ms, then `DISP` high, then at least 250 ms of picture before the backlight.
* **Turning off:** backlight off at least 5 ms before `DISP` goes low, then keep 3.3V for at least 100 ms.
* `DISP` follows `SCDT` in hardware. **Firmware still has to** hold the backlight until 250 ms after `SCDT` goes high, and turn it off before the Radxa stops the picture.

### 24-bit RGB Mapping (`QE[23:0]` → 40-Pin 0.5 mm FPC)

| `TFP401APZPR` Pin(s) | Signal | FPC Pin(s) | Panel Function |
| :--- | :--- | :---: | :--- |
| `LED_K` (TPS61165 SW/FB) | `LED_K` | **1** | Backlight Cathode |
| `LED_A` (TPS61165 VOUT 12V) | `LED_A` | **2** | Backlight Anode (`12V @ 100mA`) |
| `GND` | `GND` | **3, 29, 36** | Ground |
| `3V3_SW` | `VDD` | **4** | LCD Digital Logic Power (`3.3V`) |
| **30–37** (`QE16..QE23`) | `R0..R7` | **5–12** | 8-bit Red data |
| **20–27** (`QE8..QE15`) | `G0..G7` | **13–20** | 8-bit Green data |
| **10–17** (`QE0..QE7`) | `B0..B7` | **21–28** | 8-bit Blue data |
| **44** (`ODCK`) | `DCLK` | **30** | Pixel Clock (via `22 Ω` series resistor) |
| **8** (`SCDT`, via `1k`) | `DISP` | **31** | Display On/Off |
| **48** (`HSYNC`) | `HSYNC` | **32** | Horizontal Sync |
| **47** (`VSYNC`) | `VSYNC` | **33** | Vertical Sync |
| **46** (`DE`) | `DE` | **34** | Data Enable |
| `NC` | `NC` | **35, 37–40** | Unused (Non-touch panel) |

---

## 3. Shared 400 kHz I2C Bus (`IO2` SDA / `IO8` SCL)

| Device | LCSC ID | Purpose | Notes |
| :--- | :--- | :--- | :--- |
| **Bosch `BMI270`** | `C2836813` | 6-axis IMU | Lean angle, crash detection, park tamper |
| **MEMSIC `MMC5603NJ`** | `C404328` | 3-axis Magnetometer | Compass heading at stops |
| **Bosch `BME280`** | `C92489` | Barometer / Temp | Climb gradient % & altitude |
| **Vishay `VEML7700-TT`** | `C1850416` | Ambient Light Sensor | Auto day/night backlight lux |
| **I2C GPIO Expander** (`TCA9534PWR`) | `C783615` | Digital I/O | 4× Thumb-Pod buttons, `TFP401_SCDT`, see below. Not `PCF8574`: its pins start HIGH |

Addresses: `VEML7700` `0x10`, `TCA9534` `0x20`, `MMC5603NJ` `0x30`, `BMI270` `0x68`, `BME280` `0x76`.

*(Note: `AT24C02` (`C688857`) sits on the dedicated HDMI DDC I2C lines (`SCL`/`SDA` to Radxa Micro-HDMI) pre-programmed with `800×480@60Hz` EDID so Radxa outputs exact panel timing automatically.)*

### Thumb-pod connector `J5` (JST-GH, 5 pins)

`1` UP, `2` DOWN, `3` ACTION, `4` BACK, `5` GND. Buttons connect to GND, so a pressed button reads LOW. Each line has a `4.7k` pull-up, `100nF` and `1k` in series.

### `TCA9534PWR` pins (address `0x20`, `A0..A2` = `GND`)

| Pin | Net | Direction |
| :---: | :--- | :--- |
| `P0–P3` | Thumb-pod UP, DOWN, ACTION, BACK | Input, LOW while pressed |
| `P4` | `TFP401_SCDT` | Input |
| `P5` | `AUX_FOG_EN` | Output (`100k` PD). Not connected further: no fog-light driver is designed yet |
| `P6` | `BOOST_EN` | Output (`100k` PD) |
| `P7` | `PWR_BTN` | Input, HIGH while held (`10k` series, `4.7k` PD) |

---

## 4. Radxa Zero 3W 40-Pin Header (APPROVED 2026-12-31)

Checked against the Radxa Zero 3W product brief. All GPIO is 3.3V.

| Header Pin | Radxa Signal | RydeX Net | Connects To |
| :---: | :--- | :--- | :--- |
| **2, 4** | `+5.0V` | `5V_RADXA` | `TPS22965` output |
| **8 / 10** | `UART2_TX_M0` / `UART2_RX_M0` | `DBG_TX` / `DBG_RX` | Debug pads only (Linux console, 1500000 baud) |
| **16** | `UART4_RX_M1` | `RADXA_RX4` | `MAX-M10S` pin 2 (`GNSS_TXD`), via `1k` |
| **18** | `UART4_TX_M1` | `RADXA_TX4` | `MAX-M10S` pin 3 (`GNSS_RXD`), via `1k` |
| **29** | `GPIO3_B3` | `RADXA_SHDN` | `ESP32-C3` `IO6` (`SHUTDOWN_REQ`), via `1k` |
| **31** | `GPIO3_B4` | `RADXA_ALIVE` | `ESP32-C3` `IO7` (`SYS_ALIVE`), via `1k` |
| **32** | `UART5_TX_M1` | `RADXA_TX5` | `ESP32-C3` `RXD0` (`SUP_UART_RX`), via `1k` |
| **33** | `UART5_RX_M1` | `SUP_UART_TX` | `ESP32-C3` `TXD0`, via `1k` (`R41`) |
| **6, 9, 14, 20, 25, 30, 34, 39** | `GND` | `GND` | Ground |

* Enable the `rk3568-uart4-m1` and `rk3568-uart5-m1` overlays from `radxa-overlays`.
* `MAX-M10S`: `VCC` and `V_IO` from `3V3_SW`, `VIO_SEL` open, `V_BCKP` from the 3.0V LDO. Leave `TIMEPULSE` open: it shares a line with `SAFEBOOT_N`, which must not be held low at start.
* `TFP401A` and panel `VDD` use `3V3_SW`, not the always-on `+3V3`.
* The supervisor must release `SUP_UART_TX` while the Radxa is off.
* **Mounting:** the Radxa sits face up above the board with its header pins pointing down into `J9`.
* **Do not power the Radxa from its own USB-C while it is plugged in here.** Its USB-C and header 5V may be joined, so that could feed back into `5V_RADXA` and the supervisor could not switch it off.
* **GPS antenna (`J10`, `u.FL`):** use an active 2.7–3.3V antenna, about 10 mA. `MAX-M10S` powers it through `R70` (`33 Ω`, 0.5 W) and `L5` (`27 nH`, at least 300 mA). `R70` holds a shorted cable near 100 mA; the pin allows 250 mA at most. For a passive antenna, remove `R70`.
