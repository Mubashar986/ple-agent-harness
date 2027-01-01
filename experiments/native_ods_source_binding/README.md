# EXP049: native source role binding

Prespecified paired real-data harness-development comparison, not official PLE.
Inputs: two independent actual DESNZ primary energy workbooks. The 2026 edition
is the requested original; the earlier 2025 edition is archival context only,
not an adversarial substitute. The source view is an exact rendering of the
specified 2026 native values, never a replacement for the workbook.

- 2026 release: https://www.gov.uk/government/statistics/energy-consumption-in-the-uk-2026
- 2025 release: https://www.gov.uk/government/statistics/energy-consumption-in-the-uk-2025
- Both conditions: same Qwen3-4B Q4_K_M actual local CPU inference, native ODS
  join implementation, tool menu, instructions, input files, limits, temperature.
- Raw path: model supplies original ODS filename. Bound role: operator supplies
  exact role, relative filename and SHA-256, the task independently designates
  the same filename, and the schema omits the redundant model path argument.
- No source guessing, automatic authority expansion, fabricated files or injected faults.
- Primary endpoint: actual native tool call, read of correct original digest,
  independent exact 42-cell output, 7x6 shape, exact one-file ZIP, verified
  receipt-backed handoff and unchanged inputs. Secondary: paths read, response
  count, token counts, wall time. One pair only, no population-level claim.
- The independent source oracle checks 448 values against the 2026 companion
  XLSX; the 2025 workbook has different sheet structure and is not a compatible
  input to the frozen join parser. It remains real archival context.
- Default off: HARNESS_ODS_SOURCE_BINDING not set. Enable only for explicitly
  designated native annual join task. This is not a general authorization layer.

Run from repository root; download both official ODS files and the 2026 XLSX
from their original publishers. Source hashes and local model hash are pinned
in run.py. Generate source-view.txt via source.py. Then use run.py with
--variant raw-path or bound-role, --harness-dir ., --source-ods path-to-2026.ods,
--archive-ods path-to-2025.ods, --source-xlsx path-to-2026.xlsx,
--source-view path-to-source-view.txt, --model path-to-model.gguf,
--llama-server path-to-llama-server, --run-dir unique-directory.
Run verify.py with 2026 ODS, 2026 XLSX, output workspace. The operator keeps
companion XLSX out of the model workspace. See results.json for actual observed
attempts once completed.
