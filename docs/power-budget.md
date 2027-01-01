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


> **Battery mode:** the power button runs RydeX from the LiPo alone, for roughly 1.2 hours. It shuts down cleanly when the LiPo falls below 3.4V.

## 2. Motorcycle 12V Transient Protection Stage

A single-cylinder 200cc motorcycle rail sees starter sags, stator ripple, and inductive load dumps:

1. **Inline 3A Blade Fuse** at the XPulse accessory tap.
2. **TVS Clamp:** bidirectional **`SMCJ18CA`** right after the fuse, before the reverse FET. Clamps at 29.2V, against the `LMR33630` 38V absolute maximum.
3. **Reverse-Polarity Protection:** 60V P-MOSFET (**`AO4421`**) with a 12V gate zener. It sees up to about 44V during a negative surge, so a 30V part is not enough.
4. **Input LC Filter:** Ferrite/choke + `10 µF / 50V` X7R ceramic + `47 µF / 50V` electrolytic bulk capacitor.

---

## 3. Power Sequencing & Safe Linux Shutdown

Never yank power from a Linux SBC mid-write. `ESP32-C3` runs a strict power state machine:

1. **Key ON (`12V_IGN_SENSE` = HIGH):**
   * `LMR33630` supplies `5V_MAIN` (5.1V). `TPS2121` passes it to `5V_SYS`, which feeds everything. `BQ24075` only charges the LiPo.
   * `ESP32-C3` sets `BOOST_EN`, so the battery supply is already running before it is needed.
   * `ESP32-C3` boots in `<200 ms`, reads `VEML7700`, enables `TPS22965` (`RADXA_5V_EN = HIGH`), and turns on backlight smoothly once `TFP401A` sync (`DE`/clock) is present.
2. **Short Stop / Key OFF (`12V_IGN_SENSE` = LOW):**
   * `TPS2121` switches `5V_SYS` to the `TPS61235P` 5.1V boost, fed by the internal **2000 mAh 1S LiPo**.
   * `ESP32-C3` starts a configurable grace timer (e.g., **120 seconds** for traffic lights/fueling).
3. **Parked Timeout (Key stays OFF > 120 s):**
   * `ESP32-C3` drives `SHUTDOWN_REQ = HIGH` to Radxa GPIO.
   * Linux runs `systemctl poweroff` (~6–10 s), dropping `SYS_ALIVE`.
   * `ESP32-C3` waits for `SYS_ALIVE = LOW` (or 20 s safety timeout), disables `RADXA_5V_EN`, turns off backlight, then clears `BOOST_EN`. The whole board, including the `ESP32-C3`, loses power. The next key ON starts it again.
   * With park-sentry armed (not written yet), `BOOST_EN` stays on and the `ESP32-C3` sleeps instead (rough estimate 1–2 mA from the LiPo, to be measured).

---

## 4. Power Tree Design (APPROVED 2026-12-31)

Figures come from the current TI, u-blox and Radxa documents unless noted. Nothing here has been built or simulated.

```text
+12V ─ 3A fuse ─ SMCJ18CA ─ AO4421 ─ LMR33630 ─► 5V_MAIN ─┬─► TPS2121 #1 IN1 ──► 5V_SYS
                                                          └─► TPS2121 #2 IN1 ─┐
USB-C 5V (solar, power bank, charger) ──────────────────────► TPS2121 #2 IN2 ─┴─► BQ24075 ─► LiPo

2000 mAh LiPo ─► TPS61235P 5.1V boost ─► TPS2121 #1 IN2
                 ▲ BOOST_EN or power button

5V_SYS ─┬► TPS22965 ► Radxa      (RADXA_5V_EN)
        ├► TPS61165 ► backlight
        └► TLV62569 ► 3V3 ─┬► ESP32-C3, sensors, expander
                         └► TPS22918 ► 3V3_SW ► TFP401A, panel logic, MAX-M10S   (RADXA_5V_EN)
LiPo ► XC6206 3.0V ► MAX-M10S V_BCKP (always on)
```

### 4.1 Holding 5V after key-off
* **Drawn in:** `hardware/rydex-carrier/elec/layout/default/power.kicad_sch`.
* **Boost: `TPS61235PRWLR`.** Fixed 5.1V, 2.3–4.5V input, up to 3.5A output. Fed straight from the LiPo (4.2V maximum), **not** from `BQ24075` `OUT`, which can sit above 4.5V while charging. Tie `CC` to `AGND`.
* **Switch: `TPS2121RUXR`** power multiplexer, about 5 µs fast switchover, blocks reverse current. The ride load no longer passes through the charger, whose input limit is 1.5A.

| Setting | Parts (1%) | Result |
| :--- | :--- | :--- |
| `LMR33630` output | `100k / 24.3k` | 5.12V typical, 4.96–5.28V worst case |
| `TPS2121` `PR1` (from `5V_MAIN`) | `20.5k / 10k` | Switches to battery at about 4.5V |
| `TPS2121` `CP2` (from boost) | `24.9k / 10k` | About 63 mV worst-case margin against false switching, comparator offset is 40 mV maximum |
| `TPS2121` `ILM` | `30.1k` | About 3.5A limit |
| `BQ24075` `TMR` | `68k` | About 9 h charge limit (6.8 h minimum). The 5 h default is too short for 2000 mAh at 0.4A |
| `BQ24075` `ISET` / `ILIM` | `2.2k` / `2.0k` | 0.40A charge, 0.8A input limit (`EN2`=1, `EN1`=0, `SYSOFF`=0) |

* **Load check:** peak without charging is 6.75W. Riding, the buck supplies about 1.7A of its 3A, including charging. On battery the LiPo supplies up to about 2.3A at 3.3V.
* **Battery connector:** `JST-PH` is a 2A connector, so use `JST-XH` (3A). The pack and its protection board must be rated for at least 4A continuous.
* **Runtime estimate:** the 120 s grace period plus a 20 s shutdown uses about 0.2 Wh of 7.4 Wh.
* **3.3V buck:** now `TLV62569DBVR` (`45.3k / 10k`), always fed from 5V, so a low LiPo no longer matters. It replaces `MP2162`, whose datasheet could not be obtained to check its pins.

* **Added at board placement:** 1 µF each at the boost input of `TPS2121` #1 (`C87`) and at the bike input and output of #2 (`C88`, `C89`), because the nearest capacitors were 14–22 mm away.

### 4.2 Surge protection
* `SMBJ24A` clamps at 38.9V, above the 38V limit of the `LMR33630`. `SMCJ18CA` clamps at 29.2V (51.4A pulse), leaving 8.8V of margin. TVS figures are from the JLCPCB listings; check the chosen maker's datasheet at capture.
* **Limit of this protection:** it handles short spikes. It is not sized for a full load dump, such as the bike's battery coming loose at high revs. A long overvoltage should blow the fuse.

### 4.3 GNSS and UART pins
* Radxa header pins 11/13, listed earlier as a UART option, have no UART. Pins 8/10 are the Linux boot console, so they stay free for debugging.
* **GNSS:** `UART4_M1`, pins 16 (RX) and 18 (TX). **Supervisor:** `UART5_M1`, pins 32 (TX) and 33 (RX). Radxa publishes device tree overlays for both on the Zero 3.
* `V_BCKP` stays powered (28 µA) so the receiver can keep its data for a faster fix at the next start.

### 4.4 Also found
* **Battery-sense divider drained the LiPo.** `2.32k / 2.26k` takes 0.9 mA all the time, which empties 2000 mAh in about 90 days. Change to `1M / 1M` + `100 nF` (2 µA).
* **Parked drain** is then about 43 µA in total: GNSS backup, charger, divider, LDO and boost.
* **The `TFP401A` draws up to 10 mA even in power-down**, so `TPS22918` switches it off with the Radxa. This also keeps the GNSS from driving a powered-off Radxa.

### 4.5 USB-C / solar charging input
* **The bike stays the main source.** USB-C 5V only charges the LiPo, at up to 0.4A (about 2 W). RydeX uses about 4.4 W while running, so this extends battery runtime but does not sustain it.
* **Sources:** a folding solar panel with a regulated 5V USB output, a power bank or a wall charger. No built-in panel: a sun-hood-sized one would give an estimated 0.3–0.5 W.
* **Second `TPS2121RUXR`** picks the charger's source and stops the bike and USB supplies feeding each other. The bike side wins whenever it is present.

| Setting | Parts (1%) | Result |
| :--- | :--- | :--- |
| `IN1` / `IN2` | `5V_MAIN` / USB-C `VBUS` | `CP2` and `OV1` to `GND` |
| `PR1` (from `5V_MAIN`) | `33k / 10k` | Uses the bike above about 4.6V |
| `OV2` (from `VBUS`) | `46.4k / 10k` | Cuts off USB above about 6.0V. The part itself survives 24V |
| `ILM` | `80.6k` | About 1.5A limit |
| USB-C `CC1`, `CC2` | `5.1k` each to `GND` | Asks for plain 5V. Total draw stays under the 500 mA USB default |

* **Weak sun:** the `BQ24075` lowers its charge current when its input sags to about 4.3V, so a weak panel charges slowly instead of collapsing.
* **Power button (`PWR_BTN`):** starts RydeX from the LiPo with the bike off or its battery dead. Hold about a second to start, hold 1.5 s to shut down. It drives `TPS61235P` `EN` through a `BAT54C` together with `BOOST_EN`. The button line has a `4.7k` pull-down: a hot `BAT54C` leaks, and a weaker one could read as a button press.
* **Plugging in USB alone does not start RydeX.** That way an empty battery always gets the full charge current. For bench flashing, hold the button or use 12V.
* **ESD part:** leave the `USBLC6-2SC6` `VBUS` pin on its own `100 nF`, not on `VBUS`, so a faulty charger cannot destroy it.

### 4.6 Still open
1. **Heat.** With a standard 10k NTC the charger stops at about 51°C, but many LiPo cells allow charging only up to 45°C. Choose a cell rated for hot charging, or shift the cutoff. This matters in a sealed box in the sun.
2. **Bench tests before trusting it on the bike:** `5V_SYS` dip during switchover at full load, behaviour during cranking, and thermal rise.
3. **Enclosure:** needs a sealed USB-C opening and a waterproof power button.
4. **Not in firmware yet:** park-sentry, so the board always powers off fully when parked. `power_sense.ato` is updated but has not been compiled.
