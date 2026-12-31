# RydeX Linux HUD

800×480 HUD with a real offline OpenStreetMap map. Python, PySide6 and the standard library only.

```bash
go install github.com/protomaps/go-pmtiles@latest   # once
tools/fetch_map.sh                                  # once, ~45 MB, Hyderabad map and place search
python3 -m venv --system-site-packages .venv        # once
.venv/bin/pip install pyvalhalla osmium             # once
curl -fL -o maps/southern-zone.osm.pbf https://download.geofabrik.de/asia/india/southern-zone-latest.osm.pbf
.venv/bin/python tools/build_routing.py maps/southern-zone.osm.pbf hyderabad 77.75,17.00,79.00,17.80

.venv/bin/python rydex_sim.py                                  # Charminar to Ananthagiri Hills
.venv/bin/python rydex_sim.py --to 17.3833,78.4011 --name "Golconda Fort"
.venv/bin/python rydex_sim.py --serial /dev/ttyUSB0            # live ESP32-C3 power state
```

The build takes several minutes, and only the 103 MB `maps/hyderabad-routing/tiles.tar` is needed
afterwards. Without it, or without the virtual environment, the HUD follows a bundled sample GPX.

**Choosing a destination:** on the map press Space (ACTION) for *Go to*: nearest fuel, hospital, bike
repair, food, police, ATM or hotel, or *Search by name*. The letter picker only offers letters that lead
to a real place, and is locked above 5 km/h. On a PC you can also just type. Distances in the lists are
straight-line.

Press **Take a wrong turn** in the side panel to watch it reroute.

Useful options: `--from 17.36,78.47`, `--gpx FILE`, `--start-km 40`, `--zoom 14`, `--night`, `--screenshot out.png`.
Other regions: `tools/fetch_map.sh goa 73.6,14.8,74.4,15.8`, then `--map maps/goa.pmtiles`.

| File | Job |
| :--- | :--- |
| `rydex_hud/pmtiles.py`, `mvt.py` | Read vector tiles from the single `.pmtiles` file |
| `rydex_hud/map_render.py` | Heading-up map; a worker draws, the UI only shifts and rotates |
| `rydex_hud/route.py` | Guidance: next turn, distance left, off-route detection |
| `rydex_hud/router.py` | On-device motorcycle routing (Valhalla) and automatic rerouting |
| `rydex_hud/places.py`, `menu.py` | Offline place search and the 4-button destination menu |
| `rydex_hud/telemetry.py` | ESP32-C3 UART JSON parser with stale-link detection and reconnect |
| `tools/build_places.py` | Build the place database from the map file (`fetch_map.sh` runs it) |
| `tools/build_routing.py` | Build the routing data from an OpenStreetMap file |
| `tools/make_route.py` | Save a planned route as GPX |

Tests: `.venv/bin/python -m unittest discover -s tests`

## Not done yet
* **Live GPS.** Position is a replay along the route.
* Voice prompts, dashcam, saved and recent places.
* RPM, gear, engine temperature, TPMS, lean, music and calls are simulated.
* The key-off countdown is timed by the HUD; the ESP32-C3 does not send the seconds left.
* Not yet run on a Radxa Zero 3W, so its frame rate is unknown.

Routing trusts OpenStreetMap tags for two-wheeler bans, and those can be missing. **Road signs win.**
The keep-left setting assumes the region lies entirely inside India.

Map and route data © OpenStreetMap contributors (ODbL). Basemap build by Protomaps.
