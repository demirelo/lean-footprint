#!/usr/bin/env bash
# Usage: run_coreprobe.sh MATHLIB_DIR SETUP.json SOURCE.lean RUNS
# Imports SOURCE's module twice per run: as Lake does (`lake`), and with toolchain modules mapped
# to their `.olean` only (`core-exported`). Prints one line per import with peak RSS in MB.
# Fails on any non-zero exit or a missing result line, so a crashed import never yields a row.
# Works with macOS `/usr/bin/time -l` (bytes) and GNU `/usr/bin/time -v` (kbytes).
set -euo pipefail
M=$1; SETUP=$2; SRC=$3; RUNS=$4
HERE=$(cd "$(dirname "$0")" && pwd)
if [[ $(uname) == Darwin ]]; then TIMEFLAG=-l; else TIMEFLAG=-v; fi
cd "$M"
for i in $(seq 1 "$RUNS"); do
  for mode in lake core-exported; do
    if ! out=$(/usr/bin/time $TIMEFLAG lake env lean --run "$HERE/CoreProbe.lean" "$SETUP" "$SRC" "$mode" 2>&1); then
      echo "FAILED $mode run $i"; echo "$out" | tail -5; exit 1
    fi
    line=$(echo "$out" | grep -E '^[a-z-]+ modules=') || { echo "NO RESULT LINE $mode run $i"; exit 1; }
    if [[ $TIMEFLAG == -l ]]; then
      rss_mb=$(( $(echo "$out" | awk '/maximum resident set size/ {print $1}') / 1048576 ))
    else
      rss_mb=$(( $(echo "$out" | awk -F': ' '/Maximum resident set size/ {print $2}') / 1024 ))
    fi
    echo "$line rssMB=$rss_mb run=$i"
  done
done
