#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d)"
echo "Results: $work"
python "$here/fetch_sources.py" --dest "$work/data"
python "$here/discovery.py" --source "$work/data/stations.zip" list_files > "$work/list_files.json"
python "$here/discovery.py" --source "$work/data/stations.zip" inspect_schema > "$work/inspect_schema.json"
mkdir "$work/out"
timeout 90 env -i PATH="$PATH" HOME="$work" LANG=C.UTF-8 OPENBLAS_NUM_THREADS=1 python "$here/flash_generated.py" --source "$work/data/stations.zip" --out "$work/out"
python "$here/verify.py" --source "$work/data/stations.zip" --out "$work/out" --verification "$work/verification.json"
