# EXP051 — historical native measurement workbook (pre-specified)
Real public NIST historical measurements: https://catalog.data.gov/dataset/srm-2197-lot-ll-198-low-energy-charpy-v-notch-specimens-self-verification-2-mm-striker
Describe recorded values only, not conformity, equipment verification, design, safety, official certification, or expanded uncertainty. Task: group by exact machine label, calculate count, mean, sample SD, minimum and maximum, preserve all source rows. Editable native XLSX with source rows, formula-linked summary with caches, chart, and CSV summary; exact two-file ZIP. Use actual Qwen3-4B local CPU tool call via serve.py, not model training or official PLE. Single capability demonstration, not matched performance comparison. Independent verification directly reads original XML cells, checks raw rows, each group statistic, formulas, cached values, chart ranges and archive bytes. No simulation. Before model call, deterministic tool and verifier are tested on actual source only.

Actual result: one provider response and native tool call, 30.643 s task time,
839 prompt and 94 completion tokens. Original SHA read; 72 source rows (144
source cells), 24 summary CSV cells, 15 formula strings, 15 numeric cached
values, two chart range references, exact archive membership verified. The
controller produced the ZIP after native workbook and CSV outputs. No matched
baseline, model training, spreadsheet-app recalculation or official score.

Run from repository root after installing requirements:
```
python experiments/native_measurement_workbook/run.py --variant native --harness-dir . --source-xlsx /path/to/2197_LotLL-198_Data_2024-07-24.xlsx --model /path/to/Qwen3-4B-Q4_K_M.gguf --llama-server /path/to/llama-server --run-dir /path/to/new-run
python experiments/native_measurement_workbook/verify.py /path/to/2197_LotLL-198_Data_2024-07-24.xlsx /path/to/new-run/workspace
```
Source bytes are not included; download from the linked public NIST dataset.
