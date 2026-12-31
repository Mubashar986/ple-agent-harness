"""Summarize all preregistered runs, including natural failures."""
import json,sys,statistics
from pathlib import Path
root=Path(sys.argv[1])
order=["01-full","02-adaptive"]
rows=[]
for name in order:
    r=json.loads((root/name/"result.json").read_text())
    fields=["variant","complete","task_elapsed_sec","provider_attempts","provider_responses","tool_calls","read_operations","write_operations","advertised_tools","menus","first_request_bytes","prompt_tokens_observed","completion_tokens_observed","usage_returned_responses","fallback_events","unadvertised_calls","source_unchanged","verifier_exit","hashes","error"]
    row={k:r[k] for k in fields if k in r};row["run"]=name
    calls=json.loads((root/name/"calls.json").read_text()) if (root/name/"calls.json").is_file() else []
    row["per_call_usage"]=[{"prompt":c["usage"].get("prompt_tokens"),"completion":c["usage"].get("completion_tokens"),"cached":c["usage"].get("prompt_tokens_details",{}).get("cached_tokens"),"elapsed_sec":c.get("elapsed_sec")} for c in calls if c.get("usage")]
    if len(row["per_call_usage"])==r.get("provider_attempts") and all(x["cached"] is not None for x in row["per_call_usage"]):
        row["cached_prompt_tokens"]=sum(x["cached"] for x in row["per_call_usage"])
        row["uncached_prompt_tokens"]=sum(x["prompt"]-x["cached"] for x in row["per_call_usage"])
    rows.append(row)
requests=[json.loads((root/name/"request-01.json").read_text()) for name in order if (root/name/"request-01.json").is_file()]
matched=len(requests)==len(order) and all({k:v for k,v in x.items() if k!="tools"}=={k:v for k,v in requests[0].items() if k!="tools"} for x in requests)
g={}
for variant in ["full","adaptive"]:
    subset=[x for x in rows if x["variant"]==variant]
    g[variant]={"runs":len(subset),"verified":sum(x["complete"] for x in subset)}
    for key in ["task_elapsed_sec","prompt_tokens_observed","completion_tokens_observed","provider_attempts","first_request_bytes","cached_prompt_tokens","uncached_prompt_tokens"]:
        values=[x[key] for x in subset if key in x and x[key] is not None and (not key.endswith("_observed") or x.get("usage_returned_responses")==x.get("provider_attempts"))]
        g[variant][key+"_mean"]=statistics.mean(values) if len(values)==len(subset) else None
reductions={}
for metric in ["task_elapsed_sec","prompt_tokens_observed","first_request_bytes","uncached_prompt_tokens"]:
    x,y=(g[k][metric+"_mean"] for k in ["full","adaptive"])
    reductions[metric+"_percent"]=100*(x-y)/x if x and y is not None else None
successful=[x["hashes"] for x in rows if x["complete"]]
verified=[json.loads((root/n/"result.json").read_text()).get("independent_verification") for n in order]
semantic_identical=all(x["complete"] for x in rows) and verified[0]==verified[1]
print(json.dumps({"experiment":"EXP034","order":order,"first_requests_matched_except_tools":matched,"groups":g,"reductions_descriptive_not_significance":reductions,"all_verified_output_bytes_identical":len(successful)==len(order) and all(x==successful[0] for x in successful),"independently_verified_semantics_identical":semantic_identical,"runs":rows},indent=2,sort_keys=True))
