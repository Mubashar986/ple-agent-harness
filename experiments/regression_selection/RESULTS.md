# EXP-013: agent-directed held-out regression selection

Actual UCI Combined Cycle Power Plant data, Tüfekci and Kaya (2014), DOI 10.24432/C5002N, CC BY 4.0, 9,568 full-load hourly observations from 2006–2011; first workbook sheet only. Source archive SHA and split rule in protocol.md. Feature-group hash split 5,648 train / 1,950 validation / 1,970 test; 9,527 distinct predictor tuples, no identical feature tuple across partitions. No timestamps provided in this shuffled dataset, no temporal or external plant validation.

Gemini 4 Hydrogen actual free AI Studio High, no key selected, native tools disabled, four actual responses (UI 3.0+1.6+1.9+2.9 =9.4s generation only). Manual JSON tool relay; actual four regression candidates fitted locally on train and evaluated on validation, then model selected HGB as lowest validation RMSE **before** test. The engine saved the selection receipt before evaluating test, refit HGB and the mean baseline on combined train/validation, and evaluated 1,970 held-out measured samples. No further candidate testing or tuning.

| Method | Validation MAE MW | Validation RMSE MW |
|---|---:|---:|
| Mean | 14.805632 | 17.019448 |
| OLS | 3.563442 | 4.398062 |
| Random forest | 2.461529 | 3.289979 |
| HistGradientBoosting | 2.379425 | 3.157049 |

Held-out HGB MAE 2.382094 MW, RMSE 3.326006 MW; mean baseline MAE 14.887399 MW, RMSE 17.147567 MW. RMSE reduction relative to mean ≈80.60%. HGB is best of tested candidates by this validation split, not necessarily best model globally. The test was scored only for selected HGB and the mean baseline. The LLM did not itself predict the 1,970 outputs nor train its own weights. Six local fitting executions (4 candidates, selected + mean refits); 7/7 real tool requests, 11/11 exact artifact fields, correct selection, confirmed real 396-byte JSON report SHA79e595c1a9431447824b299d54b84924b733c24966c9d6aa7c6613c22683133b. Independent auditor recomputed validation/test MAE and RMSE from saved actual prediction rows and original measured labels by Python math.fsum, checked split row coverage, verifies report. Model artifacts were not serialized at original fit; the deterministic code reproduces fits; prediction evidence retained privately. No official PLE tasks, no deployment, no paid API.

Reproduction: place original archive in ../../real-data/uci-ccpp/dataset.zip; run python prepare.py. Install requirements.txt. Evaluate existing outputs: python evaluate.py --run-dir outputs/run. To replay actual model decisions into a distinct directory, engine.py --request outputs/turnN-model.json --run-dir <fresh-directory> for N=1–4. Replay is a new regression fit, not new LLM inference, and has not been run as part of this experiment. Do not tune to the test result. No raw source data/predictions in public repository; private bundle includes source-derived CSV plus prediction rows, request receipts and code.
