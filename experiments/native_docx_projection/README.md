# EXP043 — source-bound native table extraction
Actual UK Planning Inspectorate historical official statistics (24 June 2021, OGL v3.0 unless stated otherwise). Target Table 6, native Word structure, select 5 columns × 13 rows. Both native Qwen3-4B Q4_K_M arms received original Word plus same source-derived text with actual merge/empty markers. Exact protocol and source fingerprints in protocol.md. No synthetic input, model training, official task or scoreboard.

| Arm | Exact cells | Full contract | Actual responses | Task elapsed |
|---|---:|---:|---:|---:|
| Baseline, native Qwen | 5/65 (header only) | Failed | 1 | 87.57 s |
| Native typed projection, Qwen | 65/65 | Passed | 1 | 80.44 s |
| Gemini 3.8 Flash, actual text-visible UI supplement | 65/65 | CSV verified; manual packaging | 1 | 8.0 s UI |

Baseline tried read, write and zip in one model response; values were supplied before read evidence reached model. The read executed first but arguments were already generated. It wrote a wrong small CSV (invented data rows, rejected by independent verifier; never published as findings) and a byte-valid ZIP. Controller inventory correctly describes byte integrity only, NOT semantic approval. Treatment chose native DOCX projection with matching caption and exact columns, wrote only verified actual source values, then controller packaged ZIP. One response, two writes, seven reads; observed prompt/completion tokens 2,027/75 vs baseline 1,861/188. Source unchanged in both. Native output independent original XML oracle checked 8 merge continuations, 1 ordinary empty, 65 cells; companion published PDF cross-check 36 numeric cells. Gemini received actual physical cell text upfront (no source file or native tools), manually relayed exact response without data edits, verified 65/65; not matched provider/runtime/speed. See results.json. One task only; don't extrapolate.

## Reproduce
Source https://www.gov.uk/government/statistics/planning-inspectorate-statistical-release-24-june-2021 (download original DOCX and PDF). Install root requirements and pdftotext (Poppler). Pin Qwen3-4B Q4_K_M GGUF hash and llama.cpp b13852 as in run.py. Run from repo root:
```bash
python experiments/native_docx_projection/prepare.py /path/planning.docx /path/source-view.txt
python experiments/native_docx_projection/run.py --harness-dir . --source-docx /path/planning.docx --source-pdf /path/planning.pdf --source-view /path/source-view.txt --model /path/qwen.gguf --llama-server /path/llama-server --run-dir /path/new-baseline --variant baseline
python experiments/native_docx_projection/run.py --harness-dir . --source-docx /path/planning.docx --source-pdf /path/planning.pdf --source-view /path/source-view.txt --model /path/qwen.gguf --llama-server /path/llama-server --run-dir /path/new-projection --variant projection
python experiments/native_docx_projection/verify.py /path/planning.docx /path/planning.pdf /path/new-projection/workspace
```
Optional default-off HARNESS_DOCX_PROJECT=1. Exact source/caption/destination and typed column projection. Source, raw outputs/traces, learning materials omitted from public repo. Independent verifier requires original PDF; it is not a grader or tool available to the model.
