#!/usr/bin/env bash
set -eu
ROOT="$(cd "$(dirname "$0")" && pwd)"
PLAN="$(realpath "$1")"
DATA="$(realpath -m "$2")"
OUT="$(realpath -m "$3")"
mkdir -p "$OUT"
python "$ROOT/fetch_sources.py" "$DATA"
python "$ROOT/prepare.py" "$DATA" "$PLAN" "$OUT/prepared.json"
BUILD="$(mktemp -d "$OUT/build.XXXXXX")"
ln -s "${CODEX_PRIMARY_RUNTIME_NODE_MODULES:?Set artifact-tool module directory}" "$BUILD/node_modules"
cp "$ROOT/build.mjs" "$BUILD/"
"${CODEX_PRIMARY_RUNTIME_NODE:?Set Node path}" "$BUILD/build.mjs" "$OUT/prepared.json" "$OUT"
python "$ROOT/verify.py" "$DATA" "$OUT/carbon_tensile_summary.xlsx" "$OUT/verification.json"
