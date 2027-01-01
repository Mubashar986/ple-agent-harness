# EXP052 — rounded mean-temperature consistency in an actual archival CSV

Pre-specified matched real-data evaluation, not official PLE. NIST public historical inter-laboratory dataset https://catalog.data.gov/dataset/data-from-collaborative-guarded-hot-plate-tests-between-the-laboratoire-national-de-metrol (DOI 10.18434/T4XK5G; public NIST open license). The actual archive has a BOM/Unicode CSV and a text dictionary. The dictionary describes laboratory names but the source uses numeric Lab codes; preserve numeric codes exactly. Only descriptive consistency of recorded temperature columns; no thermal prediction, equipment validation, certification, safety assessment or inferred laboratory identities.

Both arms receive original ZIP and exact compact view of actual 40 rows for Round=1, Material 1..2. Calculate each group (Round,Material,Lab), count, count of nonzero absolute decimal differences between Tm and (Th+Tc)/2, maximum absolute difference in K formatted to three decimals. Four groups, same CSV and single-member ZIP required. Generic read/write/zip versus added opt-in typed native archive operator; same actual Qwen3-4B local model/settings. Primary semantic result 30 exact CSV cells, shape and archive. Separate native original digest read. Independent verifier reads original zip/CSV and uses integer centikelvin arithmetic; compare all 148 source rows in deterministic replay, not another model run. No fault injection or fictional data.

Initial pair: generic attempted archive before file existed, then requested an archive member as a top-level path; file peer stopped on scope error without granting access. Typed completed 30/30. This is an incomplete-baseline comparison only. A subsequent recovery pair changes only the file peer's response to an out-of-scope request: instead of aborting the peer, it returns a real denial and retains the same strict allowlist. Both arms use the same deny mode; no access expansion or artificial injected error. Keep original attempt separately.

Results: initial generic 2 actual responses, then stopped on scope error,
zero writes. Initial typed 1 response, 30/30 exact and original digest read,
40.274s. Explicit-denial recovery generic 6/6 responses, three denied
top-level member requests, zero writes, incomplete in 70.736s. Recovery typed
1/1 response, 30/30 exact, 39.621s. Both typed outputs identical. Generic has
no semantic score or comparable completed-task latency. Ten actual responses,
four attempts; one numbered experiment, not independent benchmark evidence.

Reproduce:
```
python experiments/native_zip_temperature/source.py /path/to/Interlab.zip /path/to/source-view.csv
python experiments/native_zip_temperature/run.py --variant typed --peer-denial deny --harness-dir . --source-zip /path/to/Interlab.zip --source-view /path/to/source-view.csv --model /path/to/Qwen3-4B-Q4_K_M.gguf --llama-server /path/to/llama-server --run-dir /path/to/new-run
python experiments/native_zip_temperature/verify.py /path/to/Interlab.zip /path/to/new-run/workspace
```
Use variant baseline for generic tools; peer-denial abort reproduces original
abort behavior without exercising or expanding authorization. Source archive
not distributed in repository.
