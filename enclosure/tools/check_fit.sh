#!/usr/bin/env bash
# Checks that nothing in the housing collides, and writes the printable STL files to OUT (default: ~/.cache/rydex-enclosure).
set -u
cd "$(dirname "$0")/.." || exit 1
OUT=${1:-$HOME/.cache/rydex-enclosure}
mkdir -p "$OUT"
if command -v openscad >/dev/null; then SCAD=(openscad); else SCAD=(flatpak run --user --filesystem="$PWD" --filesystem="$OUT" org.openscad.OpenSCAD); fi
run() { timeout 300 "${SCAD[@]}" -D "part=\"$1\"" -o "$OUT/$1.stl" rydex_housing.scad >"$OUT/$1.log" 2>&1; echo "exit $?" >>"$OUT/$1.log"; }
fail=0
parts=(front retainer rear)
clashes=(clash_rear clash_front clash_retainer clash_case clash_held clash_loose clash_cable)
for p in "${parts[@]}" "${clashes[@]}" clash_proof stand_board stand_radxa stand_loose stand_screen stand_cable; do
  while [ "$(jobs -rp | wc -l)" -ge 4 ]; do wait -n; done
  run "$p" &
done
wait
solid() { grep -q '^exit 0' "$OUT/$1.log" && grep -q 'Simple: *yes' "$OUT/$1.log" && ! grep -qE 'WARNING|ERROR' "$OUT/$1.log"; }
for p in "${parts[@]}"; do
  if solid "$p"; then echo "$p: ok"; else echo "$p: PROBLEM, see $OUT/$p.log"; fail=1; fi
done
for p in "${clashes[@]}"; do
  if grep -q 'top level object is empty' "$OUT/$p.log"; then echo "$p: nothing touches"; else echo "$p: COLLISION, see $OUT/$p.log"; fail=1; fi
done
if solid clash_proof; then echo "the check does notice a deliberate collision"; else echo "THE CHECK ITSELF IS BROKEN"; fail=1; fi
exit $fail
