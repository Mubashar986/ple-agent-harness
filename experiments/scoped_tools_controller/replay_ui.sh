#!/usr/bin/env bash
# Replay captured proposals, never synthesizes model responses or performs inference.
set -eu
REPO="$(realpath "$1")"; EVIDENCE="$(realpath "$2")"; OUT="$(realpath -m "$3")"
test ! -e "$OUT"; mkdir -p "$OUT/snapshot"
git -C "$REPO" archive 719b148 | tar -x -C "$OUT/snapshot"
for r in 01-full 02-scoped 03-scoped 04-full; do
 mkdir "$OUT/$r"
 (cd "$OUT/snapshot"; PYTHONPATH=. python "$REPO/experiments/scoped_tools_controller/replay_gemini_ui.py" "$EVIDENCE/source.zip" "$OUT/$r/workspace" "$EVIDENCE/$r/actions.json" "${r#*-}" > "$OUT/$r/verification.json")
 for f in air-monthly.csv air-audit.json air-results.zip; do cmp "$OUT/$r/workspace/$f" "$OUT/01-full/workspace/$f"; done
done
