"""Summarize actual ABBA runs; unavailable provider usage stays null."""
import hashlib,json,statistics,sys
from pathlib import Path

root=Path(sys.argv[1]);specs=[("01-full","full"),("02-scoped","scoped"),("03-scoped","scoped"),("04-full","full")]
rows=[];first_messages=[];first_requests=[]
for tag,variant in specs:
    p=root/("exp031-"+tag)
    r=json.loads((p/"result.json").read_text())
    req=json.loads((p/"request-01.json").read_text())
    first_messages.append(req["messages"])
    first_requests.append({k:v for k,v in req.items() if k!="tools"})
    names=[x["function"]["name"] for x in req["tools"]]
    assert names==r["advertised_tools"]
    if variant=="scoped":assert names==["measurement_audit_verified","zip_verified"]
    else:assert len(names)==9 and set(names)>={"measurement_audit_verified","zip_verified"}
    checks=r.get("independent_verification",{}).get("checks")
    if r["complete"]:assert checks==1305 and r["source_unchanged"] and r["write_operations"]==3
    calls=json.loads((p/"calls.json").read_text()) if (p/"calls.json").exists() else []
    first_usage=calls[0].get("usage") if calls else None
    rows.append({
        "run":tag,"variant":variant,"artifact_success":r["complete"],"elapsed_sec":r["task_elapsed_sec"],
        "provider_attempts":r["provider_attempts"],"provider_responses":r["provider_responses"],
        "first_prompt_tokens":first_usage.get("prompt_tokens") if first_usage else None,
        "first_completion_tokens":first_usage.get("completion_tokens") if first_usage else None,
        "total_prompt_tokens_observed":r["prompt_tokens_observed"] if r["usage_returned_responses"] else None,
        "total_completion_tokens_observed":r["completion_tokens_observed"] if r["usage_returned_responses"] else None,
        "usage_returned_responses":r["usage_returned_responses"],
        "advertised_tools":len(names),"first_request_bytes":r["first_request_bytes"],
        "actual_tools_called":r["tool_calls"],"reads":r["read_operations"],"writes":r["write_operations"],
        "checks":checks,"output_hashes":r.get("hashes"),"source_unchanged":r["source_unchanged"]
    })
assert all(m==first_messages[0] for m in first_messages)
assert all(req==first_requests[0] for req in first_requests)
success_hashes=[r["output_hashes"] for r in rows if r["artifact_success"]]
assert not success_hashes or all(h==success_hashes[0] for h in success_hashes)
variants={}
for v in ("full","scoped"):
    rr=[r for r in rows if r["variant"]==v]
    successes=[r for r in rr if r["artifact_success"]]
    prompts=[r["first_prompt_tokens"] for r in rr if r["first_prompt_tokens"] is not None]
    variants[v]={"successes":len(successes),"attempts":len(rr),"first_prompt_tokens":prompts,"mean_first_prompt_tokens":statistics.mean(prompts) if prompts else None,
        "mean_attempt_elapsed_sec":statistics.mean(r["elapsed_sec"] for r in rr),"mean_success_elapsed_sec":statistics.mean(r["elapsed_sec"] for r in successes) if successes else None,
        "first_request_bytes":rr[0]["first_request_bytes"],"tools":rr[0]["advertised_tools"]}
def pct(a,b):return 100*(a-b)/a if a is not None and b is not None and a else None
a=variants["full"];b=variants["scoped"]
print(json.dumps({"experiment":"EXP031","scope":"real matched repeated historical development task; not official PLE score","matched_first_requests_except_tools":True,"all_success_output_hashes_identical":bool(success_hashes) and all(h==success_hashes[0] for h in success_hashes),
    "runs":rows,"variants":variants,"prompt_token_reduction_percent":pct(a["mean_first_prompt_tokens"],b["mean_first_prompt_tokens"]),"request_byte_reduction_percent":pct(a["first_request_bytes"],b["first_request_bytes"]),"all_attempt_elapsed_reduction_percent":pct(a["mean_attempt_elapsed_sec"],b["mean_attempt_elapsed_sec"]),"successful_elapsed_reduction_percent":pct(a["mean_success_elapsed_sec"],b["mean_success_elapsed_sec"])},indent=2))
