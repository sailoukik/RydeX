#!/usr/bin/env bash
# Download one region of the OpenStreetMap basemap as a single offline file.
# Usage: tools/fetch_map.sh [name] [west,south,east,north]
# Needs: go install github.com/protomaps/go-pmtiles@latest
set -euo pipefail
name="${1:-hyderabad}"
bbox="${2:-77.75,17.00,79.00,17.80}"   # Hyderabad, ORR, Vikarabad/Ananthagiri, Bhongir
out="$(cd "$(dirname "$0")/.." && pwd)/maps"
tool="$(command -v go-pmtiles || command -v pmtiles || true)"
[ -n "$tool" ] || { echo "go-pmtiles not found; see the comment at the top of $0" >&2; exit 1; }
# Protomaps keeps only recent daily builds, so look up the newest one.
build="$(curl -fsS https://build-metadata.protomaps.dev/builds.json |
  python3 -c 'import json,sys; print(max(b["key"] for b in json.load(sys.stdin)))')"
mkdir -p "$out"
"$tool" extract "https://build.protomaps.com/$build" "$out/$name.part.pmtiles" --bbox="$bbox"
mv "$out/$name.part.pmtiles" "$out/$name.pmtiles"
echo "Saved $out/$name.pmtiles"
python3 "$(dirname "$0")/build_places.py" "$out/$name.pmtiles"
