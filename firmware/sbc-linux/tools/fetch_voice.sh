#!/usr/bin/env bash
# Download the offline English voice used for spoken turn prompts (~63 MB).
# Usage: tools/fetch_voice.sh
# Also needed once: .venv/bin/pip install piper-tts
set -euo pipefail
voice="en_GB-cori-medium"
out="$(cd "$(dirname "$0")/.." && pwd)/voices"
base="https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_GB/cori/medium"
mkdir -p "$out"
for ext in onnx.json onnx; do
  curl -fsSL -o "$out/$voice.$ext.part" "$base/$voice.$ext"
  mv "$out/$voice.$ext.part" "$out/$voice.$ext"
done
echo "Saved $out/$voice.onnx"
