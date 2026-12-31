"""Actual inference; optional one bounded repair on natural failure."""
import argparse,json,time,urllib.request
from pathlib import Path
from relational import *
from verify import verify
p=argparse.ArgumentParser()
p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--port',type=int,required=True);p.add_argument('--variant',choices=['schema','profile'],required=True);p.add_argument('--repair-of',type=Path)
a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
db=create_db(load_sources(a.source));stats=profile(db);(a.out/'observed-profile.json').write_text(json.dumps(stats,indent=2))
task="""Return exactly one SQLite SELECT statement (CTE allowed), no explanation or changes. Tables: loss(country_id TEXT, iso3 TEXT, year INTEGER, value REAL [loss percentage of output]); renewable(country_id TEXT, iso3 TEXT, year INTEGER, value REAL [renewable output percentage]); countries(country_id TEXT, iso3 TEXT, region TEXT). Inputs include only actual reported non-null economy-year values, aggregate groups excluded. Return every economy-year key appearing in EITHER indicator, including when only one indicator has a record. Match same entity and same year, include region from metadata. Exact columns in this order: country_id, year, region, loss_pct, renewable_pct, status. For missing indicator keep NULL, never impute. status='both' if both records exist, 'loss_only' if only loss, 'renewable_only' if only renewable. Sort by country_id, year. No duplicate key, no invented data or totals. SQLite 3.55 supports FULL OUTER JOIN and CTEs."""
if a.variant=='profile':task+='\nObserved data-profile facts (not answer rows): '+json.dumps(stats,separators=(',',':'))
messages=[{'role':'system','content':'You are a bounded read-only SQL analyst. Return a single SQLite query using only the supplied tables.'},{'role':'user','content':task}]
if a.repair_of:
    prior=json.loads((a.repair_of/'result.json').read_text());assert prior['variant']==a.variant and not prior['complete'] and not prior.get('repair_of')
    if (a.repair_of/'response.json').exists():
        prior_message=json.loads((a.repair_of/'response.json').read_text())['choices'][0]['message']['content']
        messages.append({'role':'assistant','content':prior_message})
    v=prior.get('verification',{})
    diagnostic={k:v.get(k) for k in ['error','actual_rows','expected_keys','missing_keys','duplicate_keys','unexpected_keys','mismatch_count','ordered','missing_by_status'] if k in v}
    if prior.get('error'):diagnostic['execution_error']=prior['error'][:200]
    messages.append({'role':'user','content':'The actual query failed the required contract. Repair it with one SQL query, using only this actual measured diagnostic, no invented values: '+json.dumps(diagnostic,separators=(',',':'))})
req={'model':'qwen3-4b-local','messages':messages,'temperature':0,'max_tokens':512,'seed':42,'stream':False}
(a.out/'request.json').write_text(json.dumps(req,indent=2))
r={'variant':a.variant,'repair_of':a.repair_of.name if a.repair_of else None,'complete':False,'actual_provider_response':False}
t=time.monotonic()
try:
    call=urllib.request.Request(f'http://127.0.0.1:{a.port}/v1/chat/completions',json.dumps(req).encode(),{'Content-Type':'application/json'})
    with urllib.request.urlopen(call,timeout=150) as h:raw=h.read()
    (a.out/'response.json').write_bytes(raw);resp=json.loads(raw);r['actual_provider_response']=True;r['usage']=resp.get('usage');r['finish_reason']=resp['choices'][0]['finish_reason'];r['inference_sec']=time.monotonic()-t
    sql=extract_sql(resp['choices'][0]['message']['content']);(a.out/'query.sql').write_text(sql+'\n')
    names,rows=query(db,sql);write_csv(a.out/'actual-query.csv',names,rows);r['verification']=verify(a.source,a.out/'actual-query.csv');r['complete']=r['verification']['complete']
except Exception as e:r['error']=f'{type(e).__name__}: {str(e)[:240]}'
finally:r['elapsed_sec']=time.monotonic()-t;(a.out/'result.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
