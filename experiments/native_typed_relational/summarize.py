"""Aggregate public non-sensitive recorded metrics, excluding raw traces and source records."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"typed_relational_plan"))
from verify import verify
source=Path(sys.argv[1]);runs=Path(sys.argv[2])
out={"experiment":"EXP038","scope":"Actual native Qwen3-4B inference on two prior real WDI snapshots; primary integration, supplemental explicitly changed contract. Not official PLE or fresh domain test.","runs":[]}
for n in ("control","holdout","holdout-coverage"):
    run=runs/n;d=json.loads((run/"result.json").read_text());x={k:d.get(k) for k in ("dataset","variant","complete","provider_attempts","provider_responses","tool_calls","write_operations","read_operations","source_unchanged","task_elapsed_sec","prompt_tokens_observed","completion_tokens_observed","first_request_bytes","advertised_tools","verifier_exit","deterministic_inventory","handoff_paths_present","hashes")}
    x.update({"run":n,"coverage_contract":d.get("coverage_contract",False),"controller_packaged":bool(d.get("controller_archive_events")),"actual_semantic_check":verify(source/d["dataset"],d["dataset"],run/"workspace"/"measurements.csv") if (run/"workspace"/"measurements.csv").exists() else None})
    x["actual_model_plans"]=[]
    for f in sorted(run.glob("response-*.json")):
        for c in json.loads(f.read_text())["choices"][0]["message"].get("tool_calls") or []:
            if c["function"]["name"]=="typed_relational_verified":
                a=json.loads(c["function"]["arguments"]);x["actual_model_plans"].append({k:a[k] for k in ("join","keys","metadata_join") if k in a})
    out["runs"].append(x)
out["primary_complete"]=sum(x["complete"] for x in out["runs"][:2]);out["primary_total"]=2;out["supplemental_complete"]=out["runs"][2]["complete"]
print(json.dumps(out,indent=2,sort_keys=True))
