# EXP015: real document extraction, strict format failure, bounded recovery

Source: U.S. Energy Information Administration, Monthly Energy Review, December 2026, Section 7, Tables 7.2a–c, printed pp. 135–137. https://www.eia.gov/totalenergy/data/monthly/pdf/sec7.pdf (rolling URL; freeze exact SHA256 39c7001d8ceaa773c8feffc0b80d18f062174dc945abb223e211b7fbb9815f42). EIA's [reuse policy](https://www.eia.gov/about/copyrights_reuse.php) permits reuse of government data with attribution. Exact page renders at 170 DPI were inspected, and the 104 reference fields independently transcribed before inference. Oracle SHA e6823a97ec4ee3d693752f1e0fc44f2402613254e788bfc5d3010b24c1a5b71d.

Actual signed-in free AI Studio High, no API key selected or provider tools, two real calls on the same three source images and prompt. Attachment order varied because the upload completed asynchronously; the pages have distinct visible table titles. Both UIs emitted Drive upload warnings; three images and their token counts appeared before inference, and both models actually returned the specific printed values. No claim of Drive saving.

| Model | Strict task | Content | UI generation |
|---|---|---|---|
| Gemini Hydrogen | pass, valid JSON | 104/104 | 18.3s |
| Gemini Helium | fail, prose and duplicated array after first JSON | 104/104 after post-hoc bounded recovery | 21.7s |

Primary strict success 1/2 runs, not 2/2. Each model attempted one task; 104 fields are correlated (91 numeric, 13 period labels). Helium raw exact observed final response preserved. Based on its genuine format error, a separate deterministic recovery accepts two or more identical schema-valid complete arrays; it never chooses across conflicting valid candidates. Recovery was tested on this actual response only, not independent validation, not a general safe parser. Recovered report is byte identical to Hydrogen report SHA decfaa5df88335e063a53cfaedcda8ecdf7a0cba03867a48c518beb6e43d0519. Source report's independent rounding is preserved: sector residual January -1, May -1, annual +1 million kWh, other months 0. Negative pumped-storage values retained. This is utility-scale, not total including small-scale PV. No training, paid model calls, official PLE benchmark or submission.

Replay: download the exact original PDF edition (current URL may change), then `python prepare.py source.pdf pages` requires pypdf and Poppler. Model source images are privately preserved. `python run.py` validates the manually transcribed public reference and observed response text and writes CSV/JSON diagnostics. The reference/aggregate values are supplied in the experiment to reproduce evaluation, not to train the model; no raw source data or learning documents published.
