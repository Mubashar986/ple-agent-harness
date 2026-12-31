"""Summarize pre-registered trials; retain all actual failures."""
import json,sys,statistics,hashlib
from pathlib import Path
root=Path(sys.argv[1])
order=["01-schema","02-profile","03-profile","04-schema"]
runs=[]
for name in order:
    p=root/name/"result.json"
    if not p.is_file():continue
    r=json.loads(p.read_text());v=r.get('verification',{})
    row={k:r.get(k) for k in ['variant','complete','actual_provider_response','finish_reason','inference_sec','elapsed_sec','usage','error']}
    row.update({'run':name,'actual_rows':v.get('actual_rows'),'expected_keys':v.get('expected_keys'),'verified_cells':v.get('verified_cells'),'expected_cells':v.get('expected_cells'),'duplicate_keys':v.get('duplicate_keys'),'missing_keys':v.get('missing_keys'),'unexpected_keys':v.get('unexpected_keys'),'mismatch_count':v.get('mismatch_count'),'verifier_error':v.get('error')})
    row['query_sha256']=hashlib.sha256((root/name/'query.sql').read_bytes()).hexdigest() if (root/name/'query.sql').is_file() else None
    row['artifact_sha256']=hashlib.sha256((root/name/'actual-query.csv').read_bytes()).hexdigest() if (root/name/'actual-query.csv').is_file() else None
    runs.append(row)
groups={}
for variant in ["schema","profile"]:
    s=[r for r in runs if r['variant']==variant];ok=[r for r in s if r['complete']]
    groups[variant]={'attempts':len(s),'actual_responses':sum(bool(r['actual_provider_response']) for r in s),'complete':len(ok),'prompt_tokens':[(r['usage'] or {}).get('prompt_tokens') for r in s],'completion_tokens':[(r['usage'] or {}).get('completion_tokens') for r in s],'inference_sec':[r['inference_sec'] for r in s]}
requests=[json.loads((root/r['run']/'request.json').read_text()) for r in runs]
def strip(x):
    y=json.loads(json.dumps(x));y['messages'][-1]['content']=y['messages'][-1]['content'].split('\nObserved read-only cardinality profile')[0];return y
matched=bool(requests) and all(strip(x)==strip(requests[0]) for x in requests)
print(json.dumps({'experiment':'EXP035','model':'Qwen3-4B GGUF Q4_K_M','primary_order':order[:2],'planned_repeat':order[2:],'observed_runs':len(runs),'first_requests_matched_except_profile':matched,'groups':groups,'runs':runs,'all_complete_artifacts_byte_identical':bool(runs) and all(r['complete'] for r in runs) and len({r['artifact_sha256'] for r in runs})==1,'source_key_profile':json.loads((root/'01-schema/observed-profile.json').read_text()),'scope_limitation':'Both indicator key domains and metadata coverage coincide in actual snapshot. Generated inner joins are correct on this snapshot, not guaranteed for absent rows in another snapshot; null-value cases only. Extra profile does not demonstrate accuracy gain. Cache and order differ, no causal latency comparison.','no_official_score':True},indent=2,sort_keys=True))
