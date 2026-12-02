#!/usr/bin/env bash
# One-time setup for a new explainer project (macOS, Apple Silicon). Safe to re-run.
set -euo pipefail
cd "$(dirname "$0")"
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
[ -x "$BLENDER" ] || { echo "Blender not found at $BLENDER (install Blender 4.2+ or set BLENDER=...)"; exit 1; }
command -v ffmpeg >/dev/null || { echo "ffmpeg missing: brew install ffmpeg"; exit 1; }
command -v node >/dev/null || { echo "node missing: brew install node"; exit 1; }
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q numpy soundfile mlx-whisper
(cd comp && [ -d node_modules ] || npm install --silent && npx playwright install chromium >/dev/null)
# CC0 realistic hand (Blender Studio "Human Base Meshes" bundle), only needed if a video uses blender/hands.py
if [ ! -f blender/assets_hbm.blend ] && [ "${NO_HANDS:-}" = "" ]; then
  d=$(mktemp -d); echo "downloading the Human Base Meshes bundle (CC0) for hands..."
  curl -sL -o "$d/hbm.zip" https://download.blender.org/demo/asset-bundles/human-base-meshes/human-base-meshes-bundle-v1.4.1.zip
  unzip -q -o "$d/hbm.zip" -d "$d/x"
  cp "$d/x/human-base-meshes-bundle-v1.4.1/human_base_meshes_bundle.blend" blender/assets_hbm.blend
  rm -rf "$d"
fi
mkdir -p data out
echo "setup ok  (Blender: $("$BLENDER" --version 2>/dev/null | head -1))"
