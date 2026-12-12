#!/bin/bash
# Run inside WSL Ubuntu. Usage: run_atheris.sh WORK_DIR SECONDS
# WORK_DIR contains injected/src, fixed/src and fuzz_nights.py (prepared by prepare_fuzz.py).
set -u
WORK="$1"
SECONDS_TO_RUN="${2:-60}"
SITE=/root/lab4-fuzz/site
OUT="$WORK/out"
rm -rf "$OUT" && mkdir -p "$OUT/injected" "$OUT/fixed"
export PYTHONPATH="$SITE"

echo "### tool versions"
python3 --version
python3 -c "import atheris, importlib.metadata as m; print('atheris', m.version('atheris'))"

echo
echo "### 1. fuzz the source containing the planted defect (${SECONDS_TO_RUN}s limit, fixed seed)"
STAY_SRC="$WORK/injected/src" python3 "$WORK/fuzz_nights.py" \
  -max_total_time="$SECONDS_TO_RUN" -seed=20261212 -artifact_prefix="$OUT/injected/" \
  > "$OUT/injected/fuzz.log" 2>&1
echo "exit code: $?"
grep -E "INFO: Seed|Test unit written|CRASH|IndexError|Done .* runs|ERROR" "$OUT/injected/fuzz.log" | head -12
CRASH=$(ls "$OUT"/injected/crash-* 2>/dev/null | head -1)
if [ -z "$CRASH" ]; then echo "NO CRASH FILE FOUND"; exit 3; fi
echo "crash input file: $(basename "$CRASH")  ($(stat -c %s "$CRASH") bytes)"

echo
echo "### 2. replay the saved input against the planted-defect source"
STAY_SRC="$WORK/injected/src" python3 "$WORK/fuzz_nights.py" "$CRASH" \
  > "$OUT/injected/replay.log" 2>&1
echo "exit code: $?"
grep -E "Traceback|IndexError|File .*domain.py" "$OUT/injected/replay.log" | head -6

echo
echo "### 3. replay the same input against the repaired source"
STAY_SRC="$WORK/fixed/src" python3 "$WORK/fuzz_nights.py" "$CRASH" \
  > "$OUT/fixed/replay.log" 2>&1
echo "exit code: $?"
tail -2 "$OUT/fixed/replay.log"

echo
echo "### 4. fuzz the repaired source for the same time budget"
STAY_SRC="$WORK/fixed/src" python3 "$WORK/fuzz_nights.py" \
  -max_total_time="$SECONDS_TO_RUN" -seed=20261212 -artifact_prefix="$OUT/fixed/" \
  > "$OUT/fixed/fuzz.log" 2>&1
echo "exit code: $?"
grep -E "Done .* runs" "$OUT/fixed/fuzz.log"
ls "$OUT"/fixed/crash-* 2>/dev/null || echo "no crash files for repaired source"
