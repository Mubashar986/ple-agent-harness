# EXP-010 — Actual climate data, matched comparison of three live Gemini models

Completed at 04:00 PKT on 31 December 2026. This was not an official PLE examination, training run, or synthetic benchmark.

Question: Can each model produce the same structured, numerical report from the same two stations and month of actual weather records without external tools? All three used a new AI Studio chat, High thinking, no API key selected, grounding/tool options disabled, and the same 2,203-character prompt. One generation per model was observed. The task measures joint arithmetic, unit reconciliation, calendar matching and adherence to JSON structure rather than engineering design judgment.

| Model | Correct fields | Whole report | UI wall time |
|---|---:|---|---:|
| Gemini 4 Hydrogen | 13/13 | Exact | 22.8 s |
| Gemini Helium | 13/13 | Exact | 30.2 s |
| Gemini 3.8 Flash | 13/13 | Exact | 119 s |

Visible header token counts: 1,819, 1,819 and 1,720 respectively. These are not verified output-token counts and must not be used as cost. One report each, thirteen dependent fields; not 39 statistically independent trials. UI times are not general service latency estimates. No model superiority claim; Hydrogen happened to finish fastest on this run.

## Recorded input and independent verification

NOAA/NCEI [GHCN-Daily](https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily), station archives USW00094728 and USW00094789 from [by_station](https://www.ncei.noaa.gov/pub/data/ghcn/daily/by_station/). July 2025. 62 station-days, 186 recorded temperature/precipitation element-days, exactly 93 per station. Missing values, duplicate station-date-element keys and nonblank quality flags were checked; none were present in the selected rows. All 62 rows in the actual model input were reconstructed from the source subsets. No invented observations.

| Station | Days | Cooling degree-day proxy (base 18°C) | Precipitation mm | Wet days ≥1 mm | Trace days |
|---|---:|---:|---:|---:|---:|
| USW00094728 | 31 | 259.5 | 102.5 | 7 | 8 |
| USW00094789 | 31 | 266.4 | 79.7 | 9 | 2 |

31 matched calendar days, 6.9 degree-day absolute difference, USW00094789 higher. Independent integer-arithmetic and decimal calculators agree; all raw model responses are retained. This historic proxy is not a physical HVAC load or system sizing result.

## Reproduce
   
- Run python verify_sources.py against supplied two source subsets.
- Run python evaluate.py to evaluate the observed responses (not a new inference).
- To regenerate the subsets, download both original station archives and run python prepare.py --source-dir <directory>. Historical NOAA files may change, in which case the archived source hashes in protocol.md must not be bypassed. The supplied subsets capture the exact records used.
- A new model run requires authorized AI Studio or appropriately configured API access and the same settings. No automated API integration or official PLE grader was tested.

Next experiment: a harder task requiring actual procedural tool calls, multi-file readback and verification. Because all three were exact here, another small arithmetic prompt cannot identify better overall model performance.
