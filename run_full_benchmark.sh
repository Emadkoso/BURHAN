#!/bin/sh
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
cd "$SCRIPT_DIR"

PYTHON="${PYTHON:-python3}"
SEEDS="${SEEDS:-40}"

export PYTHONPATH="${SCRIPT_DIR}${PYTHONPATH:+:$PYTHONPATH}"

echo "[1/4] Building the native C++ core..."
make -C burhan/core/native

echo "[2/4] Running the full Python test suite..."
"$PYTHON" -m pytest tests/ -v

echo "[3/4] Running the full benchmark..."
mkdir -p results
"$PYTHON" -m benchmarks.run_all --seeds "$SEEDS" --output results/

echo "[4/4] Running SENTIENCE examples..."
for f in examples/python/*.py; do
  [ -f "$f" ] || continue
  echo "  -> $f"
  "$PYTHON" "$f"
done

echo "Native build, tests, benchmarks, and examples completed."
