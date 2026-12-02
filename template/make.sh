#!/usr/bin/env bash
# Final build:  ./make.sh <id> [--vo recording.mp3 | --eleven] [--pct 100] [--spp 24]
#   narration -> beats -> Blender frames (crash-tolerant, resumable) -> sound cues -> captions + end card -> mix
#   => out/<id>/<id>.mp4      Watch progress in another terminal:  ./tools/progress.sh <id>
# Defaults: 24 samples, half-res ray tracing (RT_SCALE=2), about 8-10 s per 1080x1920 frame on an M-series Mac.
set -euo pipefail
cd "$(dirname "$0")"
ID="$1"; shift
EL=""; PCT=100; SPP=24; VO=""
while [ $# -gt 0 ]; do case "$1" in --eleven) EL="--eleven";; --pct) PCT=$2; shift;; --spp) SPP=$2; shift;; --vo) VO=$2; shift;; esac; shift; done
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
TAIL=$(python3 -c "import json;print(2.4 if json.load(open('brand.json')).get('endcard',True) else 0.3)")
if [ -n "$VO" ]; then .venv/bin/python tools/voiceover.py "$ID" "$VO"
elif [ -n "$EL" ] || [ ! -f "data/$ID/timeline.json" ]; then .venv/bin/python tools/tts.py "$ID" $EL; fi
mkdir -p "out/$ID"
# beats.json (and the end time) come from the scene itself
"$BLENDER" -b --python blender/render.py -- "$ID" stills 0.0 10 1 > "out/$ID/beats.log" 2>&1 || { tail -30 "out/$ID/beats.log"; exit 1; }
END=$(python3 -c "import json;print(json.load(open('out/$ID/beats.json'))['end'])")
EC=$(python3 -c "print(round($END, 3))")
LAST=$(python3 -c "print(int(round(($END + $TAIL) * 30)))")
FR="$(pwd)/out/$ID/final_frames_${PCT}"
mkdir -p "$FR"
echo "$LAST" > "out/$ID/last_frame"; echo "$FR" > "out/$ID/frames_dir"
RT_SCALE=${RT_SCALE:-2} python3 blender/run_frames.py "$ID" 0 "$LAST" "$PCT" "$SPP" "$FR"
.venv/bin/python tools/sfx.py "$ID" "$EC" "$TAIL"
node comp/comp.mjs "$ID" "$FR" 30 "$EC"
.venv/bin/python tools/mix.py "$ID"
echo "-> out/$ID/$ID.mp4"
