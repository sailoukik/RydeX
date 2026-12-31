# Power Budget & Motorcycle 12V Protection (`Radxa Zero 3W` Edition)

## 1. System Power Budget

Because RydeX runs a **Radxa Zero 3W**, a **TFP401A HDMI→RGB bridge**, and a **900-nit 5.0" IPS backlight**, we power directly from an **ignition-switched +12V** tap on the XPulse 200 4V via a 3A automotive buck stage (`15W` available).

| Load Component | Typical Riding Power | Peak Power | Notes |
| :--- | :--- | :--- | :--- |
| **Radxa Zero 3W** (2GB/4GB, maps + BT) | ~1.5 W (300 mA @ 5V) | ~2.85 W (570 mA @ 5V) | ~1.0 W idle, ~2.6–2.85 W boot/routing |
| **DWIN 5.0" 900-nit Backlight** (`TPS61165`) | ~1.2 W (12V @ 100 mA) | ~1.4 W (w/ boost loss) | Scales down at dusk/night via `VEML7700` |
| **DWIN LCD Logic + `TFP401A` Bridge** | ~0.7 W (~210 mA @ 3.3V) | ~1.0 W (~300 mA @ 3.3V) | `800×480@60Hz` (~30 MHz PCLK, below 370 mA max) |
| **`ESP32-C3` + `MAX-M10S` + Sensors** | ~0.35 W | ~0.6 W | Low-power bike supervisor + 5–10 Hz GPS |
| **MIPI-CSI 1080p Dashcam** (optional) | ~0.6 W | ~0.9 W | Active only when recording |
| **Backup LiPo Charging** (`BQ24075`) | 0–2.0 W (400 mA cap) | 2.0 W | Tops up 2000 mAh cell after stops |
| **Total 5V Rail Draw** | **~4.35 W (~0.87 A)** | **~8.75 W (~1.75 A)** | Safely below `LMR33630` **3A (15W)** limit |

---

## 2. Motorcycle 12V Transient Protection Stage

A single-cylinder 200cc motorcycle rail sees starter sags, stator ripple, and inductive load dumps:

1. **Inline 3A Blade Fuse** at the XPulse accessory tap.
2. **Reverse-Polarity Protection:** P-MOSFET (or `SS34` Schottky) on `+12V_IN`.
3. **TVS Clamp:** **`SMBJ24A`** across protected `+12V` input (**not sufficient as drawn**, see Open Issue 2 below).
4. **Input LC Filter:** Ferrite/choke + `10 µF / 50V` X7R ceramic + `47 µF / 50V` electrolytic bulk capacitor.

---

## 3. Power Sequencing & Safe Linux Shutdown

Never yank power from a Linux SBC mid-write. `ESP32-C3` runs a strict power state machine:

1. **Key ON (`12V_IGN_SENSE` = HIGH):**
   * `LMR33630` supplies `5.0V`; `BQ24075` powers `VSYS` and charges backup LiPo.
   * `ESP32-C3` boots in `<200 ms`, reads `VEML7700`, enables `TPS22965` (`RADXA_5V_EN = HIGH`), and turns on backlight smoothly once `TFP401A` sync (`DE`/clock) is present.
2. **Short Stop / Key OFF (`12V_IGN_SENSE` = LOW):**
   * `BQ24075` switches to the internal **2000 mAh 1S LiPo** (**needs a 5V boost to keep the Radxa up**, see Open Issue 1).
   * `ESP32-C3` starts a configurable grace timer (e.g., **120 seconds** for traffic lights/fueling).
3. **Parked Timeout (Key stays OFF > 120 s):**
   * `ESP32-C3` drives `SHUTDOWN_REQ = HIGH` to Radxa GPIO.
   * Linux runs `systemctl poweroff` (~6–10 s), dropping `SYS_ALIVE`.
   * `ESP32-C3` waits for `SYS_ALIVE = LOW` (or 20 s safety timeout), disables `RADXA_5V_EN`, turns off backlight, and enters deep sleep (~50 µA–2 mA if park-sentry is armed).

---

## 4. Open Issues (resolve before schematic capture)

1. **No 5V source on battery.** With 12V gone, the `BQ24075` connects `OUT` to the battery, so the "5V" rail falls to about 3.0–4.2V and the Radxa may brown out at key-off. Add a 5V boost stage between `BQ24075` `OUT` and the `TPS22965`. The `MP2162` 3.3V buck also has little headroom on a low cell. Part not chosen yet.
2. **Surge clamp too close to the buck limit.** TI lists 38V absolute maximum on `LMR33630` `VIN` (36V recommended), not 42V. An `SMBJ24A` clamps at about 38.9V at full pulse current. Use a lower clamp or a higher-voltage buck. Confirm both figures in the current datasheets.
3. **GNSS has no assigned pins.** The pin map gives the `MAX-M10S` UART no Radxa pins.
