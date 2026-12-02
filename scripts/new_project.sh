#!/usr/bin/env bash
# bash new_project.sh <project dir>   Copies the pipeline template there (never overwrites an existing project) and runs setup.
set -euo pipefail
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$1"
if [ -f "$DEST/make.sh" ]; then echo "$DEST already has the pipeline; leaving it alone"; else
  mkdir -p "$DEST"; cp -R "$SKILL/template/." "$DEST/"; fi
"$DEST/setup.sh"
echo "project ready: $DEST   (demo: cd \"$DEST\" && ./preview.sh demo 20 4)"
