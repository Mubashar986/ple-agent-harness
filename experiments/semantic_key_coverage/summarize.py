"""Summarize actual observed native model outcomes, preserving semantic failures."""
import json,sys
from pathlib import Path
from reference import verify
src,runs=map(Path,sys.argv[1:3])
cfg=json.loads(Path(__file__).with_name("protocol.json").read_text())
out={"experiment":"EXP039","scope":cfg["comparison"],"runs":[]}
for case in cfg["order"]:
    name=case["dataset"]+("-coverage" if case["contract"] else "-plain")
    run=runs/name;d=json.loads((run/"result.json").read_text())
    x={k:d.get(k) for k in ["complete","provider_attempts","provider_responses","tool_calls","write_operations","read_operations","source_unchanged","task_elapsed_sec","prompt_tokens_observed","completion_tokens_observed","verifier_exit","deterministic_inventory","handoff_paths_present","hashes","fallback_events"]}
    x.update({"run":name,**case,"actual_model_plans":[],"coverage_rejection_errors":[]})
    for f in sorted(run.glob("response-*.json")):
        for c in json.loads(f.read_text())["choices"][0]["message"].get("tool_calls") or []:
            if c["function"]["name"]=="typed_relational_verified":
                a=json.loads(c["function"]["arguments"]);x["actual_model_plans"].append({k:a[k] for k in ("join","keys","metadata_join") if k in a})
    for f in sorted(run.glob("request-*.json")):
        for m in json.loads(f.read_text())["messages"]:
            if m["role"]=="tool" and "key coverage contract failed" in str(m.get("content")):
                s=json.loads(m["content"]);e=s["error"]
                if e not in x["coverage_rejection_errors"]:x["coverage_rejection_errors"].append(e)
    p=run/"workspace"/"measurements.csv"
    x["actual_semantic_check"]=verify(src/case["dataset"],case["dataset"],p) if p.exists() else None
    out["runs"].append(x)
out["plain_pass"]=sum(bool(x["complete"]) for x in out["runs"] if not x["contract"])
out["guarded_pass"]=sum(bool(x["complete"]) for x in out["runs"] if x["contract"])
print(json.dumps(out,indent=2,sort_keys=True))
