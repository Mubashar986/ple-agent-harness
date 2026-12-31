#!/usr/bin/env bash
# Run from this experiment folder. Requires Python 3 + openpyxl and approved runtime with @oai/artifact-tool.
set -eu
ROOT="$(cd "$(dirname "$0")" && pwd)"
DATA="${1:-$ROOT/local-data}"
OUT="${2:-$ROOT/local-output}"
mkdir -p "$OUT"
python "$ROOT/fetch_sources.py" "$DATA"
python "$ROOT/prepare.py" "$DATA" "$ROOT/hydrogen.initial.json" "$OUT/prepared.json"
BUILD="$(mktemp -d "$OUT/build.XXXXXX")"
ln -s "${CODEX_PRIMARY_RUNTIME_NODE_MODULES:?Set module directory containing @oai/artifact-tool}" "$BUILD/node_modules"
cp "$ROOT/build.mjs" "$ROOT/check_recalc.mjs" "$BUILD/"
"${CODEX_PRIMARY_RUNTIME_NODE:?Set bundled Node path}" "$BUILD/build.mjs" "$OUT/prepared.json" "$OUT"
python "$ROOT/verify.py" "$DATA" "$OUT/carbon_tensile_summary.xlsx" "$OUT/verification.json"
"$CODEX_PRIMARY_RUNTIME_NODE" "$BUILD/check_recalc.mjs" "$OUT/carbon_tensile_summary.xlsx"
