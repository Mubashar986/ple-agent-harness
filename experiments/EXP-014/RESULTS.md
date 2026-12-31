# EXP014 — execute model-generated read-only SQL against measured industrial energy
**Actual experiment:** two actual model responses from signed-in free Google AI Studio, provider tools off, High thinking, no API key selected, identical prompt. Exact visible answer text manually relayed (Hydrogen rendered COUNT() and Helium rendered COUNT(*); both accepted by SQLite). No query repair.
- 35,040 valid distinct 15-minute source rows from 365 labeled days, 96 rows per day. 12 month rows and 9 fields per delivered CSV.
- Hydrogen (gemini-4-hydrogen): 108/108 matching fields, 12/12 rows, all headers, UI 13.2 s.
- Helium (gemini-helium): 108/108 matching fields, 12/12 rows, all headers, UI 15.1 s.
- Both independently produced byte-identical CSV, SHA256 16e55b38fe67c4bcc52a25fc2099550b1afbb0c98571ad4249c69f20b9c4664b. Python independent integer sort/group oracle verified each field. Local execution no writes permitted by SQLite query_only and authorizer; no arbitrary external code or database extensions. SQL sandbox is a restricted experiment, not a full production sandbox.
- January: 126,238.29 kWh, peak 15-minute mean 612.56 kW, p95 492.20 kW. November peak 628.72 kW. No claims on billing demand, equipment rating or operating recommendations.
- One task per model, not 108 independent trials; no model training, paid calls, native API, official PLE data or submission.

Source: V E, S., Shin, C., & Cho, Y. (2021). Steel Industry Energy Consumption [Dataset]. UCI Machine Learning Repository. DOI https://doi.org/10.24432/C52G8C, CC BY 4.0. Source-labeled dates retained; midnight ordering ambiguous. Source archive not committed; download from https://archive.ics.uci.edu/static/public/851/steel+industry+energy+consumption.zip then run:
```sh
python run.py /path/to/dataset.zip hydrogen.sql helium.sql
```
