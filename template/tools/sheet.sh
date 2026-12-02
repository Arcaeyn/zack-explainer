#!/bin/bash
# usage: sheet.sh out.jpg cols file1 file2 ...
out=$1; cols=$2; shift 2
n=$#; ins=(); for f in "$@"; do ins+=(-i "$f"); done
fc=""; for ((i=0;i<n;i++)); do fc+="[$i]scale=270:480,drawtext=fontfile=/System/Library/Fonts/Supplemental/Arial.ttf:text=$i:x=6:y=6:fontsize=22:fontcolor=yellow:box=1:boxcolor=black@0.6[v$i];"; done
for ((i=0;i<n;i++)); do fc+="[v$i]"; done
lay=$(python3 -c "print('|'.join(f'{(i%$cols)*270}_{(i//$cols)*480}' for i in range($n)))")
ffmpeg -v error -y "${ins[@]}" -filter_complex "${fc}xstack=inputs=$n:layout=$lay:fill=white" "$out"
