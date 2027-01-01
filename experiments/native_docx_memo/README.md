# EXP042 — native editable Word output
Actual Qwen3-4B Q4_K_M CPU inference through serve.py and real WebSocket/file peer. UCI Combined Cycle Power Plant (CC BY 4.0), https://doi.org/10.24432/C5002N, 9,568 measured rows, original archive and derived CSV hashes pinned in protocol. No training, synthetic data, official task or official score.

| Run | Verified requested files | Actual responses | Writes | Task elapsed |
|---|---:|---:|---:|---:|
| Baseline initial | 0/2 | 3 | 0 | adapter interrupted |
| Optional DOCX initial | 2/2 | 1 | 2 | 79.78 s |
| Baseline corrected file peer | 0/2 | 6 | 0 | 208.54 s |
| Optional DOCX corrected peer | 2/2 | 1 | 2 | 84.84 s |

Baseline attempted PDF or text writes at a DOCX path (blocked), then archived a nonexistent file. Initial baseline exposed actual missing-file error propagation; fixed peer returns unsuccessful read instead of aborting. In corrected baseline, model also attempted read_text on 123,256-byte source (over existing text limit) and repeated invalid PDF action. All failures preserved. No invalid Word created. Treatment chose native numerical DOCX tool, controller packaged explicit ZIP and checked actual bytes. Both treatment outputs byte-identical. Independent source oracle: 19,136 original measurement cells, 18 table cells including header, six provenance/limitations checks, exact ZIP and editable table. Temperature mean 19.651231 degC, output mean 454.365009 MW. Word page rendered and checked. One task, repeat pair; no extrapolation to arbitrary documents or general model capability. Baseline text size limit is an additional constraint, not purely a format comparison.

## Reproduce
Obtain the original UCI archive at https://archive.ics.uci.edu/static/public/294/combined%2Bcycle%2Bpower%2Bplant.zip; pinned Qwen3-4B-Q4_K_M.gguf and llama.cpp b13852 (see run.py). Install root requirements plus this experiment requirements. Run from root:
```bash
python experiments/native_docx_memo/prepare.py /path/ccpp.zip /path/measurements.csv
python experiments/native_docx_memo/run.py --harness-dir . --source-zip /path/ccpp.zip --source-csv /path/measurements.csv --model /path/qwen.gguf --llama-server /path/llama-server --run-dir /path/new-baseline --variant baseline
python experiments/native_docx_memo/run.py --harness-dir . --source-zip /path/ccpp.zip --source-csv /path/measurements.csv --model /path/qwen.gguf --llama-server /path/llama-server --run-dir /path/new-docx --variant docx
python experiments/native_docx_memo/verify.py /path/ccpp.zip /path/new-docx/workspace
```
Default optional tool disabled unless HARNESS_NUMERIC_DOCX=1. Runtime requires explicitly authorized descriptive memo, source, URL, destination, bounded columns and exact declared outputs. Raw data, outputs, traces and learning lesson not public.
