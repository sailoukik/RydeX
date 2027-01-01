# Development Log (Devlog)

---

### 2026-12-29 — Stage 0: Project Kickoff & Architecture Lock
* **Named the project `RydeX`** (*Ride + Exploration*) for the **2026 Hero XPulse 200 4V (Industrial Grey)**.
* **Evaluated XPulse 200 4V cockpit & stock USB:**
  * Confirmed stock USB port behind the instrument cluster is **5V / 1A (5W)**.
  * Evaluated 4.3" vs 5.0" 1000-nit IPS displays: a 5.0" 800×480 1000-nit panel plus ESP32-S3 + GPS exceeds 1A at full afternoon brightness.
  * **Decision:** Selected **5.0" 800×480 1000-nit IPS** powered by an **ignition-switched 12V rail** via an onboard automotive 12V→5V 3A buck + TVS surge protection + `BQ24075` LiPo backup.
* **Defined Android & Phone Integration Strategy:**
  * Native **BLE HID Media Keys** for Spotify/YT Music.
  * Lightweight **Android Companion App** (`NotificationListenerService` + `TelecomManager`) for Google Maps turn-by-turn banners and incoming call ID/accept/reject.
  * **Offline OSM color tiles + Google Takeout Saved Places** on microSD for zero-signal trail navigation.
* **Initialized Git repository** in `/home/loukik/Projects/RydeX` with complete Stage 0 documentation.
* **Next up:**
  1. Finalize exact 5.0" 1000-nit panel datasheet (verify 40-pin FPC pinout & LED backlight voltage/current).
  2. Pick final KiCad / atopile workflow and capture Stage 1 schematic.

---

### 2026-12-29 — Indian Display Sourcing & Non-Touch Input Strategy
* **Found Indian domestic high-brightness 5.0" non-touch RGB display under budget (₹4,000 cap):**
  * Target panel: **`LI80480C050HA9098`** (5.0" 800×480, **900 nits** IPS, non-touch, `ST7262` parallel RGB, 40-pin 0.5 mm FPC, backlight ~12.0 V / 100 mA).
  * Domestic pricing: **~₹2,000 incl. GST** (Partsly.in `PRT-ULB-015`, Hubtronics.in, IndiaMART).
* **Confirmed No-Touch Input Strategy:**
  * Primary riding controls: **Left-grip 4-button thumb pod** (glove-proof, rain-proof).
  * Destination typing / route search: Done on Android phone (voice or keyboard in Google Maps / Companion App) and pushed over BLE to RydeX.
* **Installed `atopile` via `uv`** for code-driven schematic/PCB capture into KiCad.

---

### 2026-12-29 — Display Locked (`LI80480C050HA9098`) & Compute Path Decision
* **Locked Display:** **DWIN `LI80480C050HA9098`** (5.0" 800×480 900-nit non-touch IPS, 40-pin 0.5 mm RGB FPC).
* **Clarified Google Maps Constraint Before Stage 1 PCB:**
  * Documented **Path A (ESP32-S3: full-color OSM map + Google Takeout pins + GMaps turn-by-turn banner)** vs **Path B (Linux SBC: phone-free offline routing)**.

---

### 2026-12-29 — Compute Locked (`Radxa Zero 3W` + `TFP401A` + `ESP32-C3`)
* **Locked Compute Architecture:** Chose **Radxa Zero 3W (2 GB / 4 GB)** + onboard **TI `TFP401APZP`** HDMI-to-RGB bridge + **`ESP32-C3`** power/bike supervisor on one custom 4-layer carrier PCB.
  * Replaces phone Google Maps completely using offline India OpenStreetMap vector routing (`Organic Maps` / `Navit`), works even if the phone dies, and unlocks 1080p CSI dashcam + helmet Bluetooth voice turns.
  * `ESP32-C3` manages `12V` ignition sensing, safe Linux `poweroff` sequencing, `VEML7700` auto-dimming, and thumb-pod inputs.
* **Installed `platformio 6.2.0` (`pio`)** alongside `atopile 0.2.69` (`ato`) in user-space (`/home/loukik/.local/bin`).
* **Pushed repository to GitHub (`git@github.com:sailoukik/RydeX.git`)** using SHA-256 object format.
* **Next up:** Scaffold Stage 1 `atopile` hardware project in `hardware/` and verify `ato build`.

---

### 2026-12-29 — Zero-Cost Design & Simulation Buildout
* **Downloaded Verified KiCad Library (`easyeda2kicad`):** Pulled symbols, footprints, and 3D `.step` models into `hardware/rydex-carrier/elec/lib/` for `ESP32-C3-MINI-1-N4` (`C2838502`), `TFP401APZPR` (`C962083`), `TPS22965DSGR` (`C122837`), `USBLC6-2SC6` (`C2827654`), `AT24C02` (`C688857`), `BMI270` (`C2836813`), `MMC5603NJ` (`C404328`), `BME280` (`C92489`), and `VEML7700-TT` (`C1850416`).
* **Locked Verified PCB Pin Map:** Created `hardware/rydex-carrier/docs/pinmap.md` (strapping-safe `ESP32-C3` pinout + `TFP401APZPR` 24-bit `RGB888` ↔ 40-pin FPC mapping).
* **Created & Tested `800×480` RydeX Linux HUD Simulator (`firmware/sbc-linux/rydex_sim.py`):** Interactive PySide6 desktop simulator matching the `LI80480C050HA9098` screen resolution with Map, Live XPulse Telemetry, Rally Roadbook, Day/Night themes, TPMS alert, Incoming Call popup, and Key-OFF LiPo countdown.
* **Created Parametric 3D Enclosures (`enclosure/`):** Added OpenSCAD models `rydex_housing.scad` and `thumb_pod.scad`.
* **Built `ESP32-C3` Supervisor Firmware (`firmware/supervisor-esp32c3/`):** PlatformIO project implementing the Ignition/LiPo safe-shutdown FSM, `20 kHz` backlight PWM, and 4 Hz UART telemetry stream.

---

### 2026-12-31 — Real Offline Map in the Linux HUD
* **Main test region is Hyderabad** (city, ORR, Vikarabad/Ananthagiri Hills, Bhongir): one 40 MB `.pmtiles` vector file from the Protomaps OpenStreetMap build. Chose PMTiles over `.mbtiles` because the extract tool downloads just one region directly. OSM's own tile servers forbid bulk downloads.
* **HUD now draws the real map** heading-up with day/night themes, NH shields, fuel, hospitals and police, and follows a GPX route with turn cards and off-route warning. Sample ride: Charminar to Ananthagiri Hills (80 km).
* **ESP32-C3 telemetry** is parsed from UART. Tested over a virtual serial port, not real hardware.
* **Performance:** drawing the dense old city directly took up to 2.9 s per frame on the dev PC. After splitting the geometry and moving drawing to a worker thread, the UI thread takes about 5 ms per frame there. Not yet measured on the Radxa.
* **Found power-tree issues** (no 5V on battery, surge clamp margin, GNSS pins); see `docs/power-budget.md` §4.

---

### 2026-12-31 — On-Device Routing & Automatic Rerouting
* **Valhalla** now plans motorcycle routes on the device with no network. Chosen because it has a motorcycle profile and ready-made builds for both x86-64 and the Radxa's ARM64.
* **Hyderabad routing data:** 103 MB, built from Geofabrik's South India file. On the dev PC an 82 km route plans in about 80 ms with about 100 MB of memory. Not yet measured on the Radxa.
* **Rerouting:** after 4 s more than 60 m off route, a new route is planned on a worker thread.
* **Two-wheeler bans matter:** the first sample ride came from a car router and used the ORR, which OSM closes to motorcycles. It is now replanned with the motorcycle profile, and a test guards this. OSM tags can be incomplete, so road signs win.
* **Keep-left:** a regional extract lacks India's border, and Valhalla then assumes right-hand traffic. The build adds a stand-in border to fix this.

---

### 2026-12-31 — Offline Place Search for the 4-Button Thumb Pod
* **About 21,700 places** in a 4.6 MB database built from the offline map file itself, so no extra download.
* **Go to menu:** nearest fuel, hospital, bike repair, food, police, ATM and hotel work while riding. Search by name uses a letter picker that only offers letters leading to real places.
* **Safety choice:** search by name is locked above 5 km/h.
* On the map page the ACTION button now opens this menu instead of play/pause.

---

### 2026-12-31 — Live GPS Input
* **HUD follows a real NMEA receiver** (`--gps`) or a recorded log (`--gps-log`), smoothing between fixes and keeping the bike on the route line when within 20 m.
* **Safety behaviour:** a lost signal is shown and never triggers a reroute; heading is held when stopped; ETA uses satellite time.
* **Tested with** real recordings from the gpsd project (including a u-blox NEO-M8N) for parsing, and synthetic noisy rides for tracking and rerouting. No `MAX-M10S` hardware yet, and the real recordings contain no fast riding.

---

### 2026-12-31 — Spoken Turn Prompts
* **Offline voice:** Piper `en_GB-cori-medium` (63 MB), generated on the device. About 16 times faster than real time on the dev PC; not yet measured on the Radxa.
* **Timing depends on speed:** "turn now" comes about 4 s before the turn, is prepared in advance and interrupts other speech. Ordinary prompts wait their turn, so the distance they mention stays right.
* **Also spoken:** route start, new route, left the route, GPS lost, arrival.

---

### 2026-12-31 — Power Tree Redesign (Approved)
* **5V after key-off:** a `TPS61235P` boost from the LiPo and a `TPS2121` switch hold the Radxa at 5V. The charger no longer carries the ride load.
* **Surge clamp:** `SMBJ24A` (38.9V) could exceed the buck's 38V limit. Replaced by `SMCJ18CA` (29.2V) with a 60V reverse-polarity FET.
* **UART pins:** GNSS on Radxa pins 16/18, supervisor on 32/33. The previously listed pins 11/13 have no UART.
* **Hidden battery drain:** the battery-sense divider would have emptied a parked LiPo in about 90 days. Parked drain is now about 43 µA on paper.
* Paper design only, checked against datasheets. Not simulated or built.
* **USB-C / solar charging:** a second `TPS2121` lets a folding solar panel, power bank or wall charger top up the LiPo at about 2 W. The bike stays the main source.
* **Power button:** starts RydeX from its own battery when the bike is off or dead.
* **Supervisor firmware** now follows this design: full power-off after shutdown, battery mode and low-battery shutdown. The power logic has PC tests; nothing has run on a real ESP32-C3.

---

### 2026-12-31 — Power Schematic
* **First real schematic sheet:** 103 parts in 12 blocks. A PDF copy is in `hardware/rydex-carrier/docs/schematic.pdf`.
* **Checked:** all 291 connections in KiCad's netlist match the design list. KiCad's electrical check has no errors and one expected warning (`PWR_BTN` continues on the next sheet).
* **3.3V converter** changed from `MP2162` to `TLV62569`, because the old part's datasheet could not be obtained.
* **Hot-diode fix:** a stronger pull-down stops `BAT54C` leakage from looking like a power-button press.
* **Not done yet:** footprint sizes against datasheets, circuit simulation and board layout.

---

### 2026-12-31 — Supervisor and Sensors Schematic
* **Second sheet:** 52 parts in 6 blocks: `ESP32-C3`, USB programming, IMU and compass, pressure and light, thumb pod, buzzer.
* **Checked:** all 473 connections across both sheets match the design lists. KiCad's electrical check has no errors and two expected warnings (the serial link to the Radxa continues on a later sheet).
* **Buzzer on a cable:** common SMD piezos are only rated to 70 °C and would be muffled inside a sealed case, so the board has a driver and a locking connector instead.
* **Capacitors from the datasheets:** 2.2 µF for `MMC5603NJ` and 10 µF for `VEML7700`.
* **USB protection** clamps to 3.3V instead of `VBUS`, so the `ESP32-C3` cannot feed the charging input when no cable is plugged in.
* **Not done yet:** footprint sizes against datasheets, sensor and thumb-pod firmware, any real hardware.

---

### 2026-12-31 — Display Schematic
* **Third sheet:** HDMI socket, `TFP401A` converter, screen ID chip and the 40-pin panel connector.
* **Checked:** all 699 connections across three sheets match the design lists, with no KiCad errors and two expected warnings (Radxa serial link). All 40 panel pins match the DWIN datasheet.
* **Corrections from the datasheets:** converter pin 99 must be tied high, and the panel's `DISP` pin must rise at least 10 ms after its power. `DISP` now follows the converter's "picture present" signal instead of a plain pull-up.
* **Unknown clock edge:** the panel datasheet does not give it, so a solder jumper allows either.
* **Heat risk found:** the panel is rated for only 10–60 °C in use. Not solved yet.
* **Not done yet:** screen ID data, backlight timing in firmware, footprint sizes, any real hardware.

---

### 2027-01-01 — Radxa and GPS Schematic
* **Fourth and last sheet:** Radxa Zero 3W socket, `MAX-M10S` GPS, antenna connector, Linux console pads and Radxa standoffs.
* **Checked:** all 762 connections across four sheets match the design lists. KiCad's electrical check has no errors or warnings. Header pins match Radxa's published table, and every part's pins match its footprint pads.
* **Active GPS antenna:** it sits on a cable away from the board, so it is powered over that cable. A resistor limits the current if the cable shorts.
* **Series resistors** on the Radxa signals limit current into whichever board is switched off.
* **Heat options found:** two other 5-inch panels with the same size and pin order, rated to 70 °C and 80 °C, and an automotive version of the HDMI converter rated to 85 °C. See `hardware/schematic-notes.md`. Not decided.
* **Not done yet:** footprint sizes against datasheets, circuit simulation, board layout, any real hardware.

---

### 2027-01-01 — Screen Decision and Footprint Check
* **Screen:** the current DWIN panel stays, with a shade fitted. Its 60 °C limit still needs a real test in the sun.
* **Parts changed:** automotive HDMI converter (85 °C) and a 60V backlight diode, which also survives an unplugged screen better.
* **Footprints:** all custom ones compared with maker drawings or KiCad's own; no wrong pin numbering found. The USB-C locating holes were set to plated, now fixed. Details in `hardware/rydex-carrier/docs/footprint-check.md`.
* **Open before layout:** which end of the screen cable is pin 1.
* **Checked again after the changes:** 762 of 762 connections, no KiCad errors or warnings.

---

### 2027-01-01 — Board Outline and Placement
* **100 × 80 mm, 4 layers, one-sided assembly:** all 224 parts placed. No tracks yet. Picture and reasons in `hardware/rydex-carrier/docs/placement.md`.
* **Screen cable direction worked out** from a sibling panel's drawing. Still to be confirmed with a meter on the real panel.
* **Mistakes caught by KiCad's rule check:** unconnected holes under the HDMI converter and a 0.1 mm gap between 5V and ground on the USB-C socket. Both fixed.
* **Three small capacitors added** at the power switches. 771 of 771 connections match, no KiCad errors.
* **Enclosure** must grow by about 4 mm in width and 3 mm in depth. Not changed yet.

---

### 2027-01-01 — Enclosure Redesigned Around the Board
* **The old model could not be assembled:** nothing held the screen, and the case had no joint. It is now three prints: front with hood, retainer frame, rear shell.
* **Size:** 154 × 100 × 36 mm plus the 35 mm hood. Inside it grew 8.5 mm in width and 4.7 mm in depth, more than first estimated, because the battery needs room and so do the case screws.
* **Added:** seal groove, cable glands, USB-C, power button, breather, light sensor window, GPS antenna box. Mount inserts no longer go through the wall.
* **Collision check:** nothing touches, using stand-ins for the tall and loose parts. Not printed yet.

---

### 2027-01-01 — Board Routed
* **All 499 connections drawn** on 4 layers, no KiCad errors. Details in `hardware/rydex-carrier/docs/routing.md`.
* **HDMI pairs, GPS line and strong currents by hand,** the rest by Freerouting, run offline.
* **New checks found what KiCad does not:** up to 3.5 A going through a single small hole, and 99 holes inside small solder pads. All fixed.
* **Freerouting's `via_in_pad=false` setting did not work** (146 holes in pads instead of 99). Closing each pad in its input file did.
* Not checked: heat, radio performance, real hardware.

---

### 2027-01-01 — Factory Files and Parts List
* **Order files for JLCPCB** in `hardware/rydex-carrier/factory/`: board files, parts list, placement and prices. Nothing ordered.
* **About $290 for two assembled boards**, before bare boards, shipping and duty. Loading 86 kinds of part costs more than one board's parts, so fewer kinds would save money.
* **Comparing footprints with JLCPCB's** showed 90° and 180° differences in seven kinds of part, now corrected in the placement file.
* `docs/how-it-works.md` explains the electronics in plain language.
