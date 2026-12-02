#!/usr/bin/env bash
# Fast full preview for feedback:  ./preview.sh <id> [pct=40] [spp=12]  -> out/<id>/preview.mp4 (narration, no captions)
# Re-renders only frames that are missing: delete out/<id>/frames after changing the scene.
set -euo pipefail
cd "$(dirname "$0")"
ID="$1"; PCT=${2:-40}; SPP=${3:-12}
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
[ -f "data/$ID/timeline.json" ] || .venv/bin/python tools/tts.py "$ID"
mkdir -p "out/$ID"
"$BLENDER" -b --python blender/render.py -- "$ID" stills 0.0 10 1 > "out/$ID/beats.log" 2>&1 || { tail -30 "out/$ID/beats.log"; exit 1; }
END=$(python3 -c "import json;print(int(round(json.load(open('out/$ID/beats.json'))['end']*30)))")
echo "$END" > "out/$ID/last_frame"; echo "$(pwd)/out/$ID/frames" > "out/$ID/frames_dir"
python3 blender/run_frames.py "$ID" 0 "$END" "$PCT" "$SPP" "$(pwd)/out/$ID/frames"
ffmpeg -v error -y -framerate 30 -i "out/$ID/frames/f%04d.png" -i "data/$ID/narration.wav" -c:v libx264 -crf 22 -pix_fmt yuv420p -c:a aac -shortest "out/$ID/preview.mp4"
echo "-> out/$ID/preview.mp4"
