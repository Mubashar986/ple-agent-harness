# PLE Agent Harness — experimental research

Independent evidence-first agent-harness research. Not an official PLE submission.

## First actual model experiment: EXP-007

Qwen2.5-1.5B-Instruct Q4_K_M ran locally on CPU through llama.cpp b13501, using real measured [UCI Appliances Energy Prediction data](https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction) (Candanedo et al.; CC BY 4.0). Data has 19,735 records; the pilot evaluates 12 disjoint windows of 12 recorded observations each (144 distinct rows), on researcher-authored energy calculations. No model training or fictional data.

| Same model policy | Correct and valid | Wrong valid | Invalid output | Median seconds |
|---|---:|---:|---:|---:|
| Direct numerical answer | 0/12 | 3 | 9 | 2.63 |
| Typed calculator tool | 12/12 | 0 | 0 | 3.11 |

All 24 calls returned actual model responses. One direct invalid-format output contained the correct numerical value, so 1/12 direct was numerically correct under post-hoc lenient reading. This is an intentionally small original real-data pilot, not benchmark accuracy or a generalization claim. It demonstrates the task-specific advantage of a bounded calculator; prompt design and output-format compliance also differ. Completion tokens: direct 90, tool 216.

### Reproduce

1. Download the [original UCI ZIP](https://archive.ics.uci.edu/static/public/374/appliances+energy+prediction.zip) and extract `energydata_complete.csv` (SHA256 `2820bf712ad0275cb18b85a05250926100d8e65ebb9f4d2d016ca91ea152a25d`). The experiment uses measured energy columns, not random appended variables.
2. Download [official Qwen weights](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/main/qwen2.5-1.5b-instruct-q4_k_m.gguf) (SHA256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`) and [llama.cpp b13501](https://github.com/ggml-org/llama.cpp/releases/tag/b13501).
3. Start local server: `llama-server -m <model.gguf> --host 127.0.0.1 --port 18767 --threads 6 --ctx-size 2048 --parallel 1 --alias local-qwen -ngl 0`.
4. In Python with pandas installed, run `python experiments/real_energy/run_real.py --data <energydata_complete.csv> --out <new-directory>`.

The actual run uses one request per task and policy, temperature 0 and maximum 80 output tokens, an independently computed pandas oracle, and explicit invalid-output accounting. Results include per-call raw output and actual source observations in the specified local directory. The public repository includes the runner and measured aggregate summary but not model files or dataset copies.

## Gemini Hydrogen real-data smoke result (EXP-008)

In one actual Google AI Studio generation, Gemini 4 Hydrogen (High thinking, grounding and code execution disabled, no API key selected) answered four calculations on four of the earlier genuine UCI measurement windows. All four numerical answers and the requested JSON were valid; the independent pandas evaluator confirmed 4/4. The UI reported 18.6 seconds for the batched generation. This is not a matched comparison against the 12 separate Qwen requests; prompt and grouping differ, and the four selected windows were previously used. No official PLE task was sent to the free service.

Observed prompt/response, measured summary and offline evaluator: `experiments/gemini_studio/`. Recheck using `python experiments/gemini_studio/evaluate.py --data <energydata_complete.csv>`. UCI data excerpts attributed above, CC BY 4.0. The evaluator checks the actual captured response, not a new inference call.

## Competition protocol prototype (EXP-009)

The root contains `submission.yaml`, `serve.py`, `harness.py`, `requirements.txt`, `taskbridge.py`, and `LICENSE`. `taskbridge.py` is the official Apache-2.0 Google bridge from upstream commit `40357c967e22240509792623c54ffd4a61e044d3`; original notices retained. The new bounded harness supports real text reads, typed CSV aggregates, verified text writes, and limited read-only MCP discovery (not live-tested). It does not yet cover all engineering tasks. Gemini 4 Carbon is provisionally declared for Stage 2; no sponsored key acquired or paid local service used. Official Kaggle [overview](https://www.kaggle.com/competitions/physical-engineerings-last-exam/overview) currently lists 14 models and supplies evaluation credentials only for Stage 2 finalists. Development models may differ if documented; official dev artifacts and required kit checks are still absent. Not ready to submit.

### Actual local file-delivery results
24 real UCI measurements from rows 3000–3023. The real WebSocket peer read/wrote its own scoped filesystem, not the official evaluator. Qwen1.5B initial run (2 actual responses, 2 reads, 0 writes) failed to create report.json and falsely claimed a write. Repair (5 actual responses, 3 reads, 0 writes) still failed the task, but the terminal state accurately reported incomplete with no verified file. Both negative runs preserved. On the same measured data, Gemini Hydrogen selected actual calculator actions via AI Studio; with manual relay of actual tool results and a third unambiguous model response, report.json was written and independently verified: 7440 Wh appliances and 250 Wh lights. This manual relay is not an automated Gemini protocol run or controlled head-to-head. The initial/repair code snapshots and actual summary JSON files are in `experiments/real_protocol/versions/` and `experiments/real_protocol/`. A Gemini-specific request configuration was added after the local runs and is not yet API-tested.

To reproduce the actual local transport on your computer, start the verified Qwen llama-server as above (ctx4096, port18767, alias local-qwen, GPU layers0) and run `PORT=18768 MODEL_NAME=local-qwen OPENAI_BASE_URL=http://127.0.0.1:18767/v1 HARNESS_MAX_CALLS=12 MAX_OUTPUT_TOKENS=384 python serve.py` with websockets installed. In a second terminal, `python experiments/real_protocol/run_local.py --data <energydata_complete.csv> --out <new-directory>`. The peer creates the real scoped workspace and records actual results, including failures. This is not an official PLE dev task. No fabricated official artifacts, private research docs, secrets or restricted dataset are committed.

## Matched real-data comparison of three Gemini models (EXP-010)

Same actual NOAA/NCEI GHCN-Daily July 2025 observations (62 station-days, 186 observed element-days, two stations) and same prompt, High thinking, tool options disabled, free AI Studio without selected API key. Three actual model generations, not training or official PLE.

| Model | Correct fields | Exact report | UI elapsed |
|---|---:|---|---:|
| Gemini 4 Hydrogen | 13/13 | Yes | 22.8 s |
| Gemini Helium | 13/13 | Yes | 30.2 s |
| Gemini 3.8 Flash | 13/13 | Yes | 119 s |

All models tied on accuracy in this single task. These correlated fields do not constitute 39 independent observations; UI times are one-off observations and not API cost or service benchmarks. Independent integer and Decimal verification agreed. See `experiments/real_noaa/` for code, protocol, actual observed report JSON and aggregate summary. Source archives and provenance are documented in the protocol; regenerate the input by downloading the identified NOAA files and running prepare.py with --source-dir. No raw datasets or private lessons committed. Official PLE readiness is unchanged.

## Real annual file-tool artifact (EXP-011)

Gemini 4 Hydrogen requested three real file-analysis operations on year-long NOAA/NCEI GHCN-Daily observations (730 station-days, 2,190 observed element-days) and then one real write: 3 live model responses, 4 successful tool calls, 17/17 correct fields, one 609-byte JSON report independently verified byte-for-byte against the pandas oracle. Generation times 2.9, 2.1 and 4.8 s (UI only). The tool requests were manually relayed from free AI Studio to the actual deterministic local engine; not an automated Gemini API run or official PLE evaluation. Replay of actual recorded requests reproduced identical file bytes and receipts. One real task, no accuracy generalization or direct-matched comparator. See `experiments/annual_file_tools/` for tested code, observed actions, output summary, and reproduction instructions. Raw observations remain outside GitHub. Official PLE task access and execution still pending.


Second matched model, Gemini Helium, achieved the same verified 17/17 report with 3 live responses and 4 successful real tool requests (UI generation 3.6+1.5+6.3 seconds). Actual second report byte-identical to Hydrogen and oracle. One paired task, tied on accuracy; manual relay for both. `matched_summary.json` in the annual experiment records both.

## Actual industrial rig data (EXP-012)

UCI Condition monitoring of hydraulic systems, Helwig, Pignanelli & Schütze (DOI 10.24432/C5CW21, CC BY 4.0): 1,440 balanced real stable cycles across 48 matched condition strata, 9,590,400 real sensor samples from EPS1/FS1/TS1 processed by deterministic local tools. Hydrogen selected six actual tool operations over three live UI model responses; 18/18 report fields correct, verified 559-byte artifact byte-identical to independent oracle from original raw matrices. Manual UI relay, not native model API or official PLE. No training, prediction on new equipment, or causal claims. See `experiments/hydraulic_file_tools/` for source provenance, actual output and reproducible implementation. Raw source data and private lesson not published.

## Held-out real engineering regression (EXP-013)

UCI Combined Cycle Power Plant, Tüfekci & Kaya (2014), DOI 10.24432/C5002N CC BY 4.0, actual 9,568 observations, 5,648 train / 1,950 validation / 1,970 test grouped by predictor tuple. Hydrogen requested four actual local regression fits and selected HGB on validation before the locked test; HGB test RMSE 3.326006 MW vs training-mean baseline 17.147567 MW, 80.60% lower error on this split. Six genuine local estimator fits, four live LLM responses, 7/7 tool calls and 11/11 exact report fields; independent audit from recorded predictions. Manual relay, no LLM weight training, no future/other plant validation, not official PLE. Code and aggregate reports in `experiments/regression_selection/`; no raw data or prediction rows committed.

## Repository map
- `experiments/real_energy/run_real.py` — actual real-data matched inference runner and bounded calculator.
- `experiments/real_energy/summary.json` — measured aggregate results.
- `controller.py`, `verifier.py` — preliminary deterministic source/artifact verification scaffold. Not yet evaluated on real-world order records.

Previous fictional regression fixtures have been removed from the current branch at the owner's request and excluded from performance reporting. Future experiments use genuine permitted data and actual model inference. Private design and learning documents, credentials and gated data remain outside the public repository. Official PLE access and runner validation remain pending.

## EXP-017: Generated executable uncertainty pipeline

On 1,030 real UCI concrete measurements (428 mixtures), actual Gemini Hydrogen generated a script that ran three classical fits and produced four verified artifacts. Held group-disjoint 207 rows: RMSE 7.1069 MPa vs mean 15.4856; empirical interval coverage 192/207 rows but only 73/86 entire mixtures. No structural safety or official PLE claim. Reproducible code and summary: [EXP017](experiments/concrete_grouped_uncertainty/README.md).


## EXP-018: Native engineering workbook from two real sources

Using two public CC BY 4.0 DTU tensile-test result spreadsheets (Kumar et al., DOI 10.5281/zenodo.4033353), Hydrogen produced one live schema-only JSON plan (free Studio, 6.8 s). A deterministic local renderer built a three-sheet XLSX with 304 actual specimens, 46 live formulas and traceable source rows. Independent reopening verified 1,520 source cells, 42 statistical values and 88 other checks (1,650/1,650); logical replay and in-memory formula recalculation passed. This is one guided task, not a native model integration, autonomous schema discovery or official PLE score. Native Excel was not tested. No causal or design-validity claim. Reproduce with `bash experiments/tensile_native_workbook/run.sh` in an approved runtime containing Python/openpyxl and the bundled Node artifact-tool package. Raw records and the generated workbook are not committed. See [aggregate results](experiments/tensile_native_workbook/results.json).

## EXP-019: Real multi-file discovery and executable coverage artifacts

Gemini 3.8 Flash chose two real read-only schema discovery operations on a public archive of 12 Beijing monitoring stations (Chen 2017, UCI DOI 10.24432/C5RK5G, CC BY 4.0), then generated a reviewed Python script from the returned schema. Two genuine free Studio responses (16.2s and 135s UI), manual relay, no native API automation. The script ran unchanged and independently passed 1,096/1,096 correlated checks over one report task: 420,768 source records, 105,408 calendar-2016 station-hour rows, 103,151 valid PM2.5 and 2,257 missing, 144 monthly and 12 annual summary rows plus JSON. Replay was byte-identical. No official PLE score, forecast, health recommendation or LLM training. See [reproduction instructions](experiments/beijing_multisite_discovery/README.md).

## EXP-020: Native CAD deliverables with geometry checks

Actual NIST public-domain experimental nominal STEP geometry, not physical measurements. Gemini Hydrogen generated a Python/CadQuery 2.7 script in one real free Studio response (21.3s UI; manual relay). Source-derived four quadrant exports plus JSON, actual local execution succeeded first pass. Independent logic using shared OCCT kernel reimported parts and compared reference intersections, pairwise overlaps, volume and metadata: 52/52 checks on one task, original 100987.06165183424 mm³, summed 100987.06165182641 mm³, residual −7.83e−9 mm³. Replay verified the same geometry metrics and report bytes; native STEP bytes differ. No official PLE score, fabrication or physical certification. Code and [reproduction](experiments/nist_native_cad_partition/README.md); raw source and actual CAD outputs remain private.

## Real QIF inspection record extraction (EXP021)

One actual Gemini Hydrogen generation (51.0 s UI), schema only. On the real NIST/MTC test plate inspection, 620/620 rows and 6,200/6,200 cells match XML; all 589 comparable workbook values agree at displayed precision. 19/20 serials present; 31 unknown-serial rows preserved. Source-reported 569 PASS, 51 FAIL; not AI accuracy or physical safety certification. Byte-identical replay. [Runnable experiment](experiments/nist_qif_inspection/). Still no official PLE score.

## EXP-022: Real geographic exact optimization

Gemini Hydrogen produced an executable solver, first pass failed on the original source missing EOF. A localized parser repair produced two real route artifacts: nearest-neighbor 9,745 vs optimum 6,656 (31.70% reduction), same as independently published Concorde optimum. Independent 97/97 checks, 4 MILP solves, 10 cuts, zero gap, reproducible. [Code and verification](experiments/real_geographic_optimization/). One development task; no official PLE score.

## EXP-023: Binary archive controller integration

The root harness now exposes bounded zip_verified over the actual bytes bridge, with type-aware writes, deterministic ZIPs, explicit member/destination authorization and CRC/member/readback verification. Hydrogen and Helium each selected the correct action on one real prior workbook task, manually relayed to actual local WebSocket I/O; both generated identical 25,010-byte ZIPs. Replay and independent XLSX structural verification confirmed three sheets and 46 formulas. This does not exercise the full native agent loop or official evaluator. [Implementation and limits](experiments/binary_archive_controller/).

## EXP-024: Native PDF and ZIP controller workflow

Gemini 3.8 Flash selected two actual actions (6.5s and 5.0s), first typed native PDF renderer then ZIP after genuine receipt. Source data: 1,030 real UCI concrete observations; 2,060 projected original cells and ten statistical fields independently checked. Four reads, two writes on real local WebSocket, byte-identical PDF and ZIP from fresh source replay. Model responses manually relayed, not a native API loop or official PLE evaluator. [Implementation and reproduction](experiments/native_pdf_controller/).

- **EXP042:** Optional native editable Word measurement memo. Qwen3-4B actual inference produced DOCX + ZIP in 2/2 repetitions, baseline 0/2; verified 19,136 original values and 18 native table cells. One historical task; not an official score. [Protocol and reproduction](experiments/native_docx_memo/README.md).

- **EXP043:** Native DOCX table projection preserved merge structure, true blank, revisions and 65/65 exact cells. Qwen baseline 5/65 header only with a byte-valid but semantically invalid archive; typed tool 65/65. Gemini Flash separate manual text-visible check 65/65. [Protocol and reproduction](experiments/native_docx_projection/README.md). Not an official PLE score.
