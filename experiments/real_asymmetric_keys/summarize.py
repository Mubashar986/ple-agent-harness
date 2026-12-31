"""Summarize actual runs, preserving natural failures and separate UI inference."""
import hashlib,json,sys
from pathlib import Path
root=Path(sys.argv[1])
order=['01-schema','02-profile','03-profile','04-schema']
def record(name):
    p=root/name/'result.json'
    if not p.is_file():return None
    r=json.loads(p.read_text());v=r.get('verification',{})
    fields=['variant','complete','actual_provider_response','repair_of','finish_reason','inference_sec','elapsed_sec','usage','error','ui_reported_seconds','model']
    row={k:r.get(k) for k in fields if k in r};row['run']=name
    for k in ['actual_rows','expected_keys','verified_cells','expected_cells','duplicate_keys','missing_keys','unexpected_keys','mismatch_count','ordered','missing_by_status','actual_status_counts','error']:
        if k in v:row[('verifier_error' if k=='error' else k)]=v[k]
    for f,k in [('query.sql','query_sha256'),('actual-query.csv','artifact_sha256')]:
        if (root/name/f).is_file():row[k]=hashlib.sha256((root/name/f).read_bytes()).hexdigest()
    return row
runs=[r for n in order if (r:=record(n))]
groups={}
for variant in ['schema','profile']:
    s=[r for r in runs if r['variant']==variant]
    groups[variant]={'attempts':len(s),'actual_responses':sum(bool(x['actual_provider_response']) for x in s),'complete':sum(bool(x['complete']) for x in s),'prompt_tokens':[(r.get('usage') or {}).get('prompt_tokens') for r in s],'completion_tokens':[(r.get('usage') or {}).get('completion_tokens') for r in s],'inference_sec':[r.get('inference_sec') for r in s]}
def strip(r):
    q=json.loads((root/r['run']/'request.json').read_text());q['messages'][-1]['content']=q['messages'][-1]['content'].split('\nObserved data-profile facts')[0];return q
matched=len(runs)>=2 and all(strip(r)==strip(runs[0]) for r in runs)
repairs=[r for n in ('repair-schema','repair-profile') if (r:=record(n))]
g=record('00-gemini-flash')
ok=[r['artifact_sha256'] for r in runs+repairs+([g] if g else []) if r['complete']]
print(json.dumps({'experiment':'EXP036','primary_runs':runs,'groups':groups,'primary_matched_except_profile':matched,'separate_bounded_repairs':repairs,'supplemental_gemini_3_8_flash_ui':g,'all_successful_artifacts_byte_identical':bool(ok) and len(set(ok))==1,'actual_source_profile':json.loads((root/'01-schema/observed-profile.json').read_text()),'crosscheck':json.loads((root/'crosscheck-js.json').read_text()),'scope':'Observed-only real reporting, not synthetic faults; all results on one snapshot, no statistical or causal timing claim; different UI settings/provider make Gemini supplemental only. No official score.'},indent=2,sort_keys=True))
