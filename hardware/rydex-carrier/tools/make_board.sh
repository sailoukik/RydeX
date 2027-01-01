#!/usr/bin/env bash
# Rebuilds the routed board from the schematic and board_plan.py, then checks it. Takes up to 30 minutes, mostly the auto-router.
# It OVERWRITES elec/layout/default/rydex-carrier.kicad_pcb: do not run it after editing the board by hand.
#
# Needs the KiCad 10 Flatpak, python3 with numpy and pillow, and in $CACHE (default ~/.cache/rydex-kicad):
#   freerouting/freerouting-2.6.0.jar, java25/ (a Java 25 runtime) and venv/ (numpy, scipy, pillow)
set -eu
cd "$(dirname "$0")/.."
CACHE=${CACHE:-$HOME/.cache/rydex-kicad}
OUT=$CACHE/pcb
BOARD=$PWD/elec/layout/default/rydex-carrier.kicad_pcb
SCHEMATIC=$PWD/elec/layout/default/rydex-carrier.kicad_sch
SYMBOLS=~/.local/share/flatpak/runtime/org.kicad.KiCad.Library.Symbols/x86_64/stable/active/files/symbols
PRINTS=/app/extensions/Library/Footprints/footprints
mkdir -p "$OUT" "$CACHE/cfg" "$CACHE/freerouting/home"
kicad() { flatpak run --user --filesystem="$CACHE" --env=KICAD_CONFIG_HOME="$CACHE/cfg" --command="$1" org.kicad.KiCad "${@:2}"; }

kicad kicad-cli sch export netlist --format kicadsexpr -o "$OUT/board.net" "$SCHEMATIC"
python3 tools/check_netlist.py "$OUT/board.net"
python3 tools/list_parts.py "$SYMBOLS" "$OUT/parts.json"
kicad python3 "$PWD/tools/export_footprints.py" "$OUT/parts.json" "$OUT/fp.json" "$PRINTS"
python3 tools/place_board.py "$OUT/fp.json" "$OUT/pos.json"
kicad python3 "$PWD/tools/build_board.py" "$OUT/board.net" "$OUT/pos.json" "$OUT/fp.json" "$PRINTS" "$BOARD"
kicad python3 "$PWD/tools/route_prepare.py" "$BOARD" "$OUT/board.dsn"
# The router reports usage to its makers, so it runs without a network
HOME=$CACHE/freerouting/home unshare -rn "$CACHE/java25/bin/java" -Xmx3g -Djava.awt.headless=true -Duser.home="$CACHE/freerouting/home" \
  -jar "$CACHE/freerouting/freerouting-2.6.0.jar" -de "$OUT/board.dsn" -do "$OUT/board.ses" --gui.enabled=false \
  --router.autorouter.max_passes=60 --router.optimizer.enabled=false --router.max_threads=1 >"$OUT/router.log" 2>&1
kicad python3 "$PWD/tools/route_finish.py" "$BOARD" "$OUT/board.ses"
kicad python3 "$PWD/tools/export_copper.py" "$BOARD" "$OUT/copper.json"
failed=0
kicad kicad-cli pcb drc --severity-error --schematic-parity --exit-code-violations -o "$OUT/drc.rpt" "$BOARD" || failed=1
python3 tools/check_pads.py "$OUT/copper.json" || failed=1
python3 tools/check_signals.py "$OUT/copper.json" || failed=1
"$CACHE/venv/bin/python" tools/check_drop.py "$OUT/copper.json" || failed=1
python3 tools/draw_plan.py "$OUT/fp.json" "$OUT/pos.json" docs/placement.png
python3 tools/draw_copper.py "$OUT/copper.json" docs/copper.png
[ $failed = 0 ] && echo "ALL CHECKS PASSED" || echo "SOMETHING FAILED, see above"
exit $failed
