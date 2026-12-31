# EXP-024 — native numeric PDF renderer plus ZIP delivery
Root controller exposes numeric_pdf_verified. It reads an explicitly named bounded numeric CSV, calculates count/mean/min/max/sample SD using Decimal, renders a deterministic single-page PDF with source citation and limitations via ReportLab, verifies text and then writes and reads back actual bytes. The existing zip_verified packages the actual PDF. This is a bounded descriptive renderer, not a generic CAD or spreadsheet solver, structural design certification, or official PLE result.
Real source: I-Cheng Yeh, UCI Concrete Compressive Strength, CC BY 4.0, DOI 10.24432/C5PK67. The 1030 original observations' age and strength columns are extracted in source order. No file content sent to free Gemini 3.8 Flash; two actual High responses (6.5s and 5.0s UI) selected first PDF then ZIP after actual receipt. Manual UI relay, actual local WebSocket file operations. Independent verifier reads original XLS, compares all 2060 projected data cells, calculates ten summary fields using separate variance identity and checks PDF extraction and ZIP member. Re-downloaded source and replay both actions on fresh directory in one session; exact bytes reproduced.
Reproduce from repository root with installed Python dependencies (root requirements.txt and xlrd==2.0.1 for original XLS extraction only). 
```sh
mkdir -p actual-input
curl -fLsS 'https://archive.ics.uci.edu/static/public/165/concrete+compressive+strength.zip' -o actual-input/source.zip
python experiments/native_pdf_controller/prepare.py actual-input/source.zip actual-input/concrete-measurements.csv
PYTHONPATH=. python experiments/native_pdf_controller/actual_bridge.py actual-input first-model-action.json second-model-action.json
python experiments/native_pdf_controller/verify.py actual-input/source.zip actual-input
```
Supply actual captured model actions; the raw model response/trace and source data are not redistributed. Test PDFs remain private. The actual_bridge.py endpoint is a real local file endpoint, not the official evaluator. Official model API loop, Docker and gated artifacts are not verified. Known constraints: lexical input/output authorization, not complete semantic policy or remote symlink enforcement; output type completion heuristics are not full artifact manifest checks.
