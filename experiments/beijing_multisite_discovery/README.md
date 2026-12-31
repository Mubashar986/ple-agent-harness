# EXP-019 — Multi-file discovery and generated reporting
Chen, S. (2017), [Beijing Multi-Site Air Quality](https://doi.org/10.24432/C5RK5G), UCI ML Repository, CC BY 4.0. Actual historical station measurements only; no imputation, simulation or health inference. Provenance: source/archive digests in results.json and fetch_sources.py.

Actual Gemini 3.8 Flash, free signed-in AI Studio (High, provider tools disabled), first chose list_files + inspect_schema (16.2s UI), then generated Python using actual returned member names/headers and the fixed contract (135s UI). Both local discovery operations were genuinely executed, but tool requests and schema were relayed manually; no automatic Gemini API calls. The generated script was reviewed and transferred unchanged except one trailing newline; FNV-1a 7dfaa5d7 over 10,385 original characters. It passed all 1,096 checks across three artifacts on one task, including 144 station-month rows/12 stations. 420,768 source hours, 105,408 selected 2016 station-hour records, 103,151 valid PM2.5 and 2,257 missing. Independent standard library CSV/Decimal verifier checked the original archive separately; replay byte-identical. This is not 1,096 independent tasks, official PLE, or evidence of general autonomous deployment. No model training.

Reproduce with Python 3 and pandas==2.2.3, GNU timeout and network access to UCI:
```bash
bash experiments/beijing_multisite_discovery/run.sh
```
Runner replays the captured script against source bytes; it does not make another model call. Code is specific to this trusted pinned archive, reviewed before execution; reduced environment and timeout are not a hardened security sandbox. No raw records, private traces or learning documents in this repository. Missing measurements may be nonrandom, so observed means do not establish health or causal rankings.
