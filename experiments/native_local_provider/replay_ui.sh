#!/usr/bin/env bash
# Reproduce actual captured actions only, without any model inference.
set -eu
REPO="$(realpath "$1")"; EVIDENCE="$(realpath "$2")"; OUT="$(realpath -m "$3")"
test ! -e "$OUT"
mkdir -p "$OUT"
for item in baseline:567db43:d68761782496957a9c2bfb7f1b9e678b63f62121e0ec28549649eb319d0616eb typed:8446d1d:b0998c5050a49cae52528bc47fa2e3d41f116e1eab8b88f926f8278de78f8c40; do
 IFS=: read -r variant commit digest <<< "$item"
 root="$OUT/$variant"; mkdir -p "$root"
 git -C "$REPO" archive "$commit" | tar -x -C "$root"
 echo "$digest  $root/harness.py" | sha256sum -c
 mkdir "$root/workspace"
 (cd "$root"; python experiments/native_pdf_controller/prepare.py "$EVIDENCE/source.zip" workspace/concrete-measurements.csv
 echo "ede5e08e2cc0456d52009f711266be743484d72860bbeb0db85757b9288a1808  workspace/concrete-measurements.csv" | sha256sum -c
 PYTHONPATH=. python experiments/native_pdf_controller/actual_bridge.py workspace "$EVIDENCE/$variant/action1.json" "$EVIDENCE/$variant/action2.json" > receipts.json
 python experiments/native_pdf_controller/verify.py "$EVIDENCE/source.zip" workspace > verification.json)
done
cmp "$OUT/baseline/verification.json" "$OUT/typed/verification.json"
cmp "$OUT/baseline/workspace/concrete-report.pdf" "$OUT/typed/workspace/concrete-report.pdf"
cmp "$OUT/baseline/workspace/concrete-deliverables.zip" "$OUT/typed/workspace/concrete-deliverables.zip"
