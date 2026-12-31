"""Aggregate actual primary Qwen and separate supplemental actual UI pair."""
import json,hashlib,sys
from pathlib import Path
root=Path(sys.argv[1]);order=['01-control-direct','02-control-typed','03-holdout-typed','04-holdout-direct']
def read(n):
    p=root/n/'result.json'
    if not p.is_file():return None
    r=json.loads(p.read_text());v=r.pop('verification',{});v.pop('examples',None)
    r['run']=n;r['verification']=v
    for f,k in [('query.sql','query_sha256'),('actual-query.csv','artifact_sha256')]:
        if (root/n/f).is_file():r[k]=hashlib.sha256((root/n/f).read_bytes()).hexdigest()
    return r
runs=[r for n in order if (r:=read(n))]
ui=[r for n in ['ui-typed','ui-direct'] if (r:=read(n))]
def strip_request(r):
    q=json.loads((root/r['run']/'request.json').read_text());q['messages'][-1]['content']=q['messages'][-1]['content'].split('\nOUTPUT INTERFACE: ')[0];return q
groups={}
matched={}
for variant in ['direct','typed']:
    x=[r for r in runs if r['variant']==variant]
    groups[variant]={'attempts':len(x),'actual_responses':sum(bool(r['actual_provider_response']) for r in x),'complete':sum(bool(r['complete']) for r in x),'prompt_tokens':[(r.get('usage') or {}).get('prompt_tokens') for r in x],'completion_tokens':[(r.get('usage') or {}).get('completion_tokens') for r in x],'inference_sec':[r.get('inference_sec') for r in x]}
for d in ['control','holdout']:
    x=[r for r in runs if r['dataset']==d]
    matched[d]=len(x)==2 and strip_request(x[0])==strip_request(x[1])
print(json.dumps({'experiment':'EXP037','primary_qwen':runs,'groups':groups,'matched_per_dataset_except_interface':matched,'supplemental_gemini_ui':ui,'source_profile_js':json.loads((root/'crosscheck-js.json').read_text()),'scope':'Same real task/profile per pair; typed host handles syntax/serialization with limited choices, not arbitrary SQL capability. Two data pairs, one model attempt each condition, no broad causal timing claim. Separate Gemini UI settings, 1 pair on holdout only. No official score.'},indent=2,sort_keys=True))
