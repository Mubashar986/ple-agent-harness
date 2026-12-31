"""Summarize actual primary and separately changed-contract recovery results."""
import json,sys,subprocess
from pathlib import Path
root=Path(sys.argv[1])
primary=json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name("analyze.py")),str(root)],text=True))
partial=json.loads((root/"01-full/partial-independent-verification.json").read_text())
r=json.loads((root/"03-repair-full/result.json").read_text())
keys=["complete","task_elapsed_sec","provider_attempts","provider_responses","tool_calls","controller_archive_events","read_operations","write_operations","prompt_tokens_observed","completion_tokens_observed","usage_returned_responses","verifier_exit","hashes","independent_verification"]
repair={k:r[k] for k in keys if k in r}
frames=json.loads((root/"01-full/protocol-frames.json").read_text())
failure_errors=sum("tool=read_text error" in str(x) for x in frames)
adaptive=json.loads((root/"02-adaptive/result.json").read_text())
print(json.dumps({"experiment":"EXP034","primary_matched":primary,"primary_full_partial_verified":partial,
    "primary_full_read_text_errors":failure_errors,"changed_contract_repair":repair,
    "recovery_not_matched_comparison":True,"successful_workbook_semantics_same":r.get("independent_verification")==adaptive.get("independent_verification"),
    "primary_artifacts_success":sum(x["complete"] for x in primary["runs"]),
    "total_actual_trials":3,"total_full_deliveries":sum(x["complete"] for x in primary["runs"])+int(r["complete"]),
    "no_official_score":True},indent=2,sort_keys=True))
