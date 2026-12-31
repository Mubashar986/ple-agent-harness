#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source_dir="${1:-sources}"
out="${2:-result}"
python fetch_sources.py "$source_dir"
env -i PATH="$PATH" LANG=C.UTF-8 timeout 30 python -I hydrogen_generated.py "$source_dir/PlateResults_20_samples.QIF" "$out"
python verify.py "$source_dir/PlateResults_20_samples.QIF" "$source_dir/nist_mtc_crada_plate_Origin_Nikon_Touch_MultiSPC-1.xlsx" "$out"
