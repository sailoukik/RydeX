#!/usr/bin/env bash
# Writes the order files for JLCPCB into factory/, from the board as it stands. Needs the KiCad 10 Flatpak, python3 and curl.
set -eu
cd "$(dirname "$0")/.."
CACHE=${CACHE:-$HOME/.cache/rydex-kicad}
OUT=$CACHE/pcb
BOARD=$PWD/elec/layout/default/rydex-carrier.kicad_pcb
WORK=$(mktemp -d "$OUT/gerber.XXXX")
mkdir -p factory
kicad() { flatpak run --user --filesystem="$CACHE" --env=KICAD_CONFIG_HOME="$CACHE/cfg" --command="$1" org.kicad.KiCad "${@:2}"; }

kicad kicad-cli pcb drc --severity-error --schematic-parity --exit-code-violations -o "$OUT/drc.rpt" "$BOARD"
kicad kicad-cli pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts \
  --subtract-soldermask -o "$WORK/" "$BOARD"
kicad kicad-cli pcb export drill --excellon-separate-th -o "$WORK/" "$BOARD"
kicad python3 "$PWD/tools/export_parts.py" "$BOARD" "$OUT/order.json"
python3 - "$WORK" factory/gerbers.zip <<'P'
import sys, zipfile
from pathlib import Path
with zipfile.ZipFile(sys.argv[2], "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(Path(sys.argv[1]).iterdir()):
        z.write(f, f.name)
        print(f.name, f.stat().st_size)
P
python3 tools/fetch_catalogue.py "$OUT/order.json" "$OUT/catalogue.json"
python3 tools/factory_files.py "$OUT/order.json" "$OUT/catalogue.json" factory
