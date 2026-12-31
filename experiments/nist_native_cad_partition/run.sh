#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d)"
echo "Results: $work"
if [ "$#" -gt 1 ]; then echo 'Usage: run.sh [verified-official.zip]' >&2; exit 2; fi
if [ "$#" -eq 1 ]; then
  archive="$1"
else
  archive="$work/official.zip"
  curl --fail --location --max-time 90 --max-filesize 1000000 'https://www.nist.gov/document/nisttestartifactver3bzip' --output "$archive"
fi
python "$here/fetch_sources.py" --archive "$archive" --dest "$work/data"
mkdir "$work/out"
timeout 180 env -i PATH="$PATH" HOME="$work" LANG=C.UTF-8 OPENBLAS_NUM_THREADS=1 python "$here/hydrogen_generated.py" --source "$work/data/nominal.step" --out "$work/out"
timeout 240 env HOME="$work" python "$here/verify.py" --source "$work/data/nominal.step" --out "$work/out" --verification "$work/verification.json"
