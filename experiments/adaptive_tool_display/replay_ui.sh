#!/usr/bin/env bash
# Replay captured real Gemini UI proposals on exact historical code and actual data.
set -eu
REPO="$(realpath "$1")"; EVIDENCE="$(realpath "$2")"; OUT="$(realpath -m "$3")"
test ! -e "$OUT"; mkdir -p "$OUT/snapshot"
git -C "$REPO" archive fb85616 | tar -x -C "$OUT/snapshot"
CODE="$REPO/experiments/adaptive_tool_display"
for v in full adaptive; do
 mkdir -p "$OUT/$v/workspace"
 python "$CODE/prepare_ui_source.py" "$EVIDENCE/source.zip" "$OUT/$v/workspace/slump-measurements.csv"
 (cd "$OUT/snapshot"; PYTHONPATH=. python "$CODE/actual_ui_bridge.py" "$OUT/$v/workspace" "$v" "$EVIDENCE/$v/action1.json" "$EVIDENCE/$v/action2.json" "$EVIDENCE/$v/action3.json" > "$OUT/$v/receipts.json"; python experiments/adaptive_tool_display/verify.py "$EVIDENCE/source.zip" "$OUT/$v/workspace" > "$OUT/$v/verification.json")
done
cmp "$OUT/full/verification.json" "$OUT/adaptive/verification.json"
cmp "$OUT/full/workspace/slump-report.pdf" "$OUT/adaptive/workspace/slump-report.pdf"
cmp "$OUT/full/workspace/slump-deliverables.zip" "$OUT/adaptive/workspace/slump-deliverables.zip"
