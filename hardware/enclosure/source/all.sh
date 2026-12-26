#!/bin/sh
# Makes, checks and pictures the case:  PY=python3 ./all.sh [output folder]
cd "$(dirname "$0")" || exit 1
PY=${PY:-python3}; OUT=${1:-out}
$PY case.py "$OUT" || exit 1
$PY check.py "$OUT" --only fit > "$OUT/check-fit.txt" 2>&1 &
$PY check.py "$OUT" --only model > "$OUT/check-model.txt" 2>&1 &
xvfb-run -a $PY pictures.py "$OUT" > /dev/null 2>&1 || echo "no pictures" &
wait
grep -hv '^ok' "$OUT"/check-*.txt
