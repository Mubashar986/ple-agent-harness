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

## Repository map
- `experiments/real_energy/run_real.py` — actual real-data matched inference runner and bounded calculator.
- `experiments/real_energy/summary.json` — measured aggregate results.
- `controller.py`, `verifier.py` — preliminary deterministic source/artifact verification scaffold. Not yet evaluated on real-world order records.

Previous fictional regression fixtures have been removed from the current branch at the owner's request and excluded from performance reporting. Future experiments use genuine permitted data and actual model inference. Private design and learning documents, credentials and gated data remain outside the public repository. Official PLE access and runner validation remain pending.
