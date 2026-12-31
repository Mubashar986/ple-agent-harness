# EXP-020 — Native CAD partition with verification
Source: National Institute of Standards and Technology, [NIST Additive Manufacturing Test Artifact](https://www.nist.gov/el/intelligent-systems-division-73500/production-systems-group/nist-additive-manufacturing-test), experimental nominal STEP design, U.S. public domain per NIST. Original public STEP archive is pinned by SHA-256. This is digital sectional inspection only, not measurement of manufactured samples, physical certification, or a manufacturing procedure.

Actual free Gemini 4 Hydrogen High, tools off, one 21.3-second UI response, manually relayed complete Python. Generated script was transferred with exact 7,520-character FNV-1a 0xa2d6f7d4 (trailing newline added) and reviewed before execution. It inspected the actual source and computed vertical midplanes; four native STEP outputs preserve nominal geometry and placement. Five deliverables including report.json. Separate low-level OCCT validation against original STEP (shared kernel, independent logic) checked validity, volume conservation, source/quadrant intersection, six pairwise disjoint interiors, source-defined boundary planes, report fields: 52/52 checks passed on one task. Original volume 100987.06165183424 mm³; total reimported volume 100987.06165182641 mm³; residual −7.82893e−9 mm³. No actual physical measurement inferred.

Fresh replay actual check metrics and JSON bytes identical; STEP bytes differ (native export metadata/entity labels can differ). Two independently reimported sets satisfy the same source geometry checks; no byte-deterministic STEP claim. No code repair. No LLM training, native API automation or official competition result.

Replay using Python 3, CadQuery 2.7.0, GNU timeout and curl for NIST download (or pass the already downloaded official ZIP as the sole argument):
```sh
bash experiments/nist_native_cad_partition/run.sh
```
This reruns the captured generator, not model inference. The runner executes a reviewed script on a pinned trusted design; reduced env and timeout are not a general-purpose sandbox. Raw source geometry, outputs and private learning lesson kept outside public repository.
