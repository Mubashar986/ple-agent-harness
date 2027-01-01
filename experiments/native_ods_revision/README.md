# EXP050 — native cross-edition reconciliation

Prespecified real-data, matched harness-development experiment, not official PLE.
Actual DESNZ Energy Consumption in the UK 2025 and 2026 publications: 
https://www.gov.uk/government/statistics/energy-consumption-in-the-uk-2025
and https://www.gov.uk/government/statistics/energy-consumption-in-the-uk-2026 .
Compare the published values for the same historical year, not yearly
consumption changes or assumptions about the cause of a revision.

Both model arms receive identical two original native ODS files and an exact
unrounded text view of 1990–1999 Table_P1, same ordered old/new role designation,
header correspondence, task and CPU Qwen3-4B Q4_K_M settings. Baseline generic
read/write/zip; candidate additionally advertises an optional deterministic
native revision operation. The original 2025 native header contains multiple
paragraphs and an explicit text:space element; the prior annual join parser
rejects it. The new bounded parser supports plain paragraphs and only bounded
explicit ODF spaces in headers, not arbitrary rich text, without modifying the
previous parser. Both exact header lists must be specified by the task, and old
and new role paths must match the designation. Distinct original paths and raw
numeric cached strings, exact decimal signed new-minus-old, no rounding.
Independent oracle checks 220+224 cell values against accompanying original XLSX
files outside the model workspace. Full 55 common-year replay checks 392 cells.

Primary semantic endpoint: exactly 77 cells including headers, shape 11x7,
exact one-file ZIP, receipt-backed handoff, unchanged sources. Separate native
provenance endpoint: semantic pass plus actual reads of both pinned native ODS
digests and observed revision call. A generic model can use the exact provided
view and receive a semantic score without native provenance. Record failures and
invalid output denominators; no synthetic or fault-injection tests. Secondary:
elapsed, responses, requests, observed tokens. One pair does not establish a
population-wide advantage.

Generate source view using source.py with 2025 ODS, 2026 ODS, 2025 XLSX,
2026 XLSX and output view path. Use run.py --harness-dir . --variant baseline
or revision --source-ods 2026.ods --archive-ods 2025.ods --source-xlsx
2026.xlsx --archive-xlsx 2025.xlsx --source-view source-view.txt --model
path-to-model.gguf --llama-server path-to-llama-server --run-dir unique-dir.
Independent verifier takes 2025 ODS, 2026 ODS, 2025 XLSX, 2026 XLSX and output dir.
Pinned source/model hashes in source.py and run.py. Default off unless
HARNESS_ODS_REVISION=1. Actual results in results.json after runs.
