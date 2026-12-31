# EXP017 — Executable engineering artifact, held-mixture uncertainty
Real UCI [Concrete Compressive Strength](https://doi.org/10.24432/C5PK67), I-Cheng Yeh, CC BY 4.0. 1,030 observed rows, 428 exact ingredient mixtures. Group-disjoint train/validation/calibration/test; 389/202/232/207 rows, 170/86/86/86 groups. This is retrospective research, not material specification or structural safety validation.

One real Gemini Hydrogen free AI Studio response (High; tools off; no API key, 12.7s displayed generation). Prompt contained schema only. Captured rendered code block, reviewed imports and I/O and ran without editing code. Save warning in browser did not prevent observed response; code copied via visible DOM after download timeout and clipboard failure. Manual relay, not native API. Three actual fits; one deterministic replay (three reconstruction fits). No LLM training or official PLE artifacts. Test labels excluded from inputs and code; verifier joins after generation/run. Human review is not a general-purpose sandbox.

Validation RMSE (MPa): ridge 10.3376, extra trees 5.8850, histogram gradient boosting 5.6427, mean 17.1853. Selected histogram gradient boosting, held RMSE 7.1069 vs mean 15.4856, MAE 5.2242 vs 12.4975. Empirical intervals cover 192/207 rows (92.75%) but only 73/86 whole mixtures (84.88%); mean width 27.2452 MPa. Calibration radius 13.6226 MPa. No naive row-level conformal guarantee under repeated mixtures: nominal 90% is a target, not a certified reliability claim. No post-holdout tuning.

Reproduce with Python 3.12 and requirements.txt. Download source from source_record.json, verify SHA256, then:
```sh
python prepare.py /path/to/source.zip input
mkdir -p run
cp -r input run/
cp hydrogen.py run/
(cd run && OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python hydrogen.py)
python verify.py .
```
All four output files were byte-identical on fresh replay. No raw data, per-row results or held labels in public repo. See metrics.json, protocol.json, preregistered.sha256 and source_record.json.
