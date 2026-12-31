# RydeX Carrier PCB (`atopile`)

Stage 1 `atopile` project for the **RydeX** custom 4-layer carrier board:
* **Compute:** Radxa Zero 3W (2 GB / 4 GB) + `ESP32-C3-MINI-1` supervisor
* **Display Bridge:** TI `TFP401APZP` (HDMI → 24-bit RGB) → 40-pin FPC (`DWIN LI80480C050HA9098`)
* **Power:** `LMR33630` (12V→5V 3A) + `BQ24075` (2000 mAh LiPo backup) + `TLV62569` (3.3V 2A) + `TPS61165` (12V/100mA LED boost)
* **Sensors:** `MAX-M10S` GNSS, `BMI270`, `MMC5603NJ`, `BME280`, `VEML7700`

## Build & Verify

```bash
cd hardware/rydex-carrier
ato build -t assertions-report -t designator-map -t variable-report
```

*(Note: `atopile 0.2.69`'s default `bom`/`netlist` targets query the legacy `components.atopileapi.com` endpoint unless local component footprints/MPNs are bound; running the offline targets above solves and verifies all circuit equations and designator maps.)*

Next step in Stage 1: bind exact KiCad footprints and LCSC/JLCPCB MPNs for the major ICs (`TFP401APZP`, `ESP32-C3-MINI-1`, `LMR33630`, `BQ24075`, `TLV62569`, `TPS61165`, `MAX-M10S`), Radxa 40-pin header, and 40-pin 0.5 mm FPC connector, then route the 4-layer board in KiCad.

## Schematic tools

* `tools/gen_sheets.py` draws the sheets from the connection lists in `tools/power_sheet.py`, `tools/supervisor_sheet.py` and `tools/display_sheet.py`. It overwrites all sheets, so stop using it once one is edited by hand in KiCad.
* `tools/check_netlist.py` compares a netlist exported by KiCad with those lists.
