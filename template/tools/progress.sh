#!/bin/bash
# Live one-line progress bar for a render started by make.sh or preview.sh:  ./tools/progress.sh <id>
# Ctrl-C stops watching; the render keeps going.
cd "$(dirname "$0")/../out/$1" || exit 1
ID=$1
while true; do
  total=$(( $(cat last_frame 2>/dev/null || echo 0) + 1 )); FR=$(cat frames_dir 2>/dev/null)
  n=$(ls "$FR" 2>/dev/null | grep -c '^f[0-9]*\.png$')
  avg=$(grep FRAME render.log 2>/dev/null | tail -60 | awk '{s+=$3;c++} END {if(c) printf "%.2f", s/c; else print 9}')
  if [ "$total" -gt 1 ] && [ "$n" -ge "$total" ] && { [ -f "$ID.mp4" ] && [ "$ID.mp4" -nt "$FR" ] || [ -f preview.mp4 ] && [ preview.mp4 -nt "$FR" ]; }; then
    printf "\r\033[K████████████████████ 100%% done\n"; break
  fi
  python3 - "$n" "$total" "$avg" <<'PY'
import sys, datetime
n,total,avg=int(sys.argv[1]),max(1,int(sys.argv[2])),float(sys.argv[3])
left=max(0,(total-n)*avg)+(150 if n<total else 60)
pct=min(1,n/total); w=20; f=int(pct*w)
eta=(datetime.datetime.now()+datetime.timedelta(seconds=left)).strftime("%-I:%M %p")
stage="" if n<total else " finishing"
sys.stdout.write(f"\r\033[K{'█'*f}{'░'*(w-f)} {pct*100:3.0f}% {int(left//3600)}h{int(left%3600//60):02d}m left ~{eta}{stage}")
sys.stdout.flush()
PY
  sleep 10
done
