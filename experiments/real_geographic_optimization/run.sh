#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p input output
curl -fLsS --max-time 30 https://www.math.uwaterloo.ca/tsp/world/dj38.tsp -o input/dj38.tsp
echo 'abdd86fd061acef713a571750a8f290cef804fe6b61eb768f8623be7ad8038bd  input/dj38.tsp' | sha256sum -c -
env -i PATH="$PATH" HOME=/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 timeout 90s python solver_repaired.py input/dj38.tsp output
python verify.py input/dj38.tsp output
