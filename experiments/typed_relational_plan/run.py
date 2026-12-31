"""Actual model request and real bounded artifact verification, no retries."""
import argparse,json,time,urllib.request
from pathlib import Path
from engine import *
from verify import verify
p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--port',type=int,required=True);p.add_argument('--dataset',choices=['control','holdout'],required=True);p.add_argument('--variant',choices=['direct','typed'],required=True)
a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
spec=CFG['data'][a.dataset];src=a.source/a.dataset;db=create_db(load_sources(src,a.dataset),a.dataset);stats=profile(db)
(a.out/'observed-profile.json').write_text(json.dumps(stats,indent=2))
task=f"""Benign historical reporting task. Tables left_measurements(country_id TEXT, year INTEGER, value REAL [{spec['left_unit']}]), right_measurements(country_id TEXT, year INTEGER, value REAL [{spec['right_unit']}]), countries(country_id TEXT, region TEXT). Input includes every actual non-null economy-year record in the published indicators, excludes aggregate groups. Return one row for EVERY distinct economy-year in EITHER indicator, matching same entity and same year, include region from countries. Exact columns: country_id, year, region, left_value, right_value, status. Missing indicator remains NULL, never zero or imputed. status is both, left_only or right_only as applicable. Sort by country_id,year. No duplicate key, invented values or causal/operational inference. SQLite 3.55 supports FULL OUTER JOIN and CTEs. Actual structural profile (not raw values): {json.dumps(stats,separators=(',',':'))}"""
iface="Return exactly one read-only SQLite SELECT statement (CTE allowed), no explanation. Use only the supplied tables." if a.variant=='direct' else """Return exactly one JSON plan, no explanation or SQL. Fields: join is one of inner, left, right, full; keys is either ["country_id"] or ["country_id","year"]; metadata_join is inner or left. A trusted host compiles the chosen indicator join and keys, joins metadata to the combined keys, preserves missing values as NULL, generates required columns/status and sorts. Choose the operations that implement the task; your choices are not corrected or substituted."""
req={'model':'qwen3-4b-local','messages':[{'role':'system','content':'You are a bounded data analyst. Follow the task and exact requested output interface.'},{'role':'user','content':task+'\nOUTPUT INTERFACE: '+iface}],'temperature':0,'max_tokens':512,'seed':42,'stream':False}
(a.out/'request.json').write_text(json.dumps(req,indent=2));r={'dataset':a.dataset,'variant':a.variant,'complete':False,'actual_provider_response':False};t=time.monotonic()
try:
    call=urllib.request.Request(f'http://127.0.0.1:{a.port}/v1/chat/completions',json.dumps(req).encode(),{'Content-Type':'application/json'})
    with urllib.request.urlopen(call,timeout=150) as h:raw=h.read()
    (a.out/'response.json').write_bytes(raw);resp=json.loads(raw);r['actual_provider_response']=True;r['usage']=resp.get('usage');r['finish_reason']=resp['choices'][0]['finish_reason'];r['inference_sec']=time.monotonic()-t
    content=resp['choices'][0]['message']['content']
    if a.variant=='typed':
        plan=parse_plan(content);(a.out/'plan.json').write_text(json.dumps(plan,indent=2));r['plan']=plan
        sql=compile_plan(plan);r['host_compiled']=True
    else:sql=extract_sql(content);r['host_compiled']=False
    (a.out/'query.sql').write_text(sql+'\n')
    names,rows=query(db,sql);write_csv(a.out/'actual-query.csv',names,rows)
    r['verification']=verify(src,a.dataset,a.out/'actual-query.csv');r['complete']=r['verification']['complete']
except Exception as e:r['error']=f'{type(e).__name__}: {str(e)[:250]}'
finally:r['elapsed_sec']=time.monotonic()-t;(a.out/'result.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
