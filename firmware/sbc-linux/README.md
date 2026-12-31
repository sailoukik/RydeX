# RydeX Linux HUD

800×480 HUD with a real offline OpenStreetMap map. Python, PySide6 and the standard library only.

```bash
go install github.com/protomaps/go-pmtiles@latest   # once
tools/fetch_map.sh                                  # once, ~40 MB, Hyderabad region
python3 rydex_sim.py                                # replay the sample ride
python3 rydex_sim.py --serial /dev/ttyUSB0          # live ESP32-C3 power state
```

Useful options: `--gpx FILE`, `--start-km 40`, `--zoom 14`, `--night`, `--screenshot out.png`.
Other regions: `tools/fetch_map.sh goa 73.6,14.8,74.4,15.8`, then `--map maps/goa.pmtiles`.

| File | Job |
| :--- | :--- |
| `rydex_hud/pmtiles.py`, `mvt.py` | Read vector tiles from the single `.pmtiles` file |
| `rydex_hud/map_render.py` | Heading-up map; a worker draws, the UI only shifts and rotates |
| `rydex_hud/route.py` | GPX guidance: next turn, distance left, off-route detection |
| `rydex_hud/telemetry.py` | ESP32-C3 UART JSON parser with stale-link detection and reconnect |
| `tools/make_route.py` | Plan a GPX with turn instructions at home (**needs internet**) |

Tests: `python3 -m unittest discover -s tests`

## Not done yet
* **On-device routing and rerouting.** The HUD follows a pre-planned GPX and warns when off route.
* **Live GPS.** Position is a replay along the GPX.
* **Place search**, voice prompts, dashcam.
* RPM, gear, engine temperature, TPMS, lean, music and calls are simulated.
* The key-off countdown is timed by the HUD; the ESP32-C3 does not send the seconds left.
* Not yet run on a Radxa Zero 3W, so its frame rate is unknown.

Map and route data © OpenStreetMap contributors (ODbL). Basemap build by Protomaps.
