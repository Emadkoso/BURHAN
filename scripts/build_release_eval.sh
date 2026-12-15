#!/usr/bin/env sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
VERSION=$(sed -n 's/^version = "\([^"]*\)"$/\1/p' "$ROOT/pyproject.toml")
test -n "$VERSION"
cd "$ROOT"
make -C sentience/core/native
OUT="$ROOT/dist/eval"
rm -rf "$OUT"
mkdir -p "$OUT"
cp -R sentience "$OUT/"
mkdir -p "$OUT/sentience/core/native/build"
cp sentience/core/native/build/libsentience_core.so "$OUT/sentience/core/native/build/"
cp sentience/evaluator_demo.py "$OUT/sentience/evaluator_demo.py"
cp README.md LICENSE LICENSE-COMMERCIAL.md NOTICE IP_AUDIT_CLEANUP.md "$OUT/"
cp -R docs "$OUT/"
cp pyproject.toml requirements.txt "$OUT/"
(
  cd "$OUT"
  find . -type f -print | LC_ALL=C sort > MANIFEST.txt
)
tar -C "$ROOT/dist" -czf "$ROOT/dist/sentience-eval-$VERSION.tar.gz" eval
printf 'Evaluation bundle: %s\n' "$ROOT/dist/sentience-eval-$VERSION.tar.gz"
printf 'Manifest: %s\n' "$OUT/MANIFEST.txt"
