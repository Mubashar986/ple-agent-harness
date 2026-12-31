"""Actual local model request, generated query, genuine source SQL execution."""
import argparse,csv,hashlib,json,time,urllib.request
from pathlib import Path
from relational import *
from verify import verify
p=argparse.ArgumentParser()
p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
p.add_argument('--port',type=int,required=True);p.add_argument('--variant',choices=['schema','profile'],required=True)
a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
doc=load_sources(a.source);db=create_db(doc);stats=profile(db)
(a.out/'observed-profile.json').write_text(json.dumps(stats,indent=2))
task="""Return ONE SQLite SELECT statement, no explanation, no data literals except required status labels, no modifications. Database: population(country_id TEXT, iso3 TEXT, year INTEGER, value REAL [people]); access(country_id TEXT, iso3 TEXT, year INTEGER, value REAL [percent]); countries(country_id TEXT, iso3 TEXT, region TEXT). All source records are 2021-2023. Output one row for every distinct source economy/aggregate-year key in either indicator (including aggregate and missing records for audit). Correctly join indicator rows for the same entity AND same year and metadata for region. Exact output columns in order: country_id, year, region, population, access_pct, status, estimated_without_access. Population and access are raw values or NULL, never impute. Status 'aggregate' when region='Aggregates'; otherwise 'missing' when metadata or either value absent; otherwise 'eligible'. Estimated_without_access = population*(1-access_pct/100.0) only for eligible, NULL otherwise. No summing regional aggregates with economies. Use stable key order country_id, year. Use the actual schema; do not guess result rows."""
if a.variant=='profile':task+="\nObserved read-only cardinality profile (data facts, not answers): "+json.dumps(stats,separators=(',',':'))
req={'model':'qwen3-4b-local','messages':[{'role':'system','content':'You are a bounded read-only SQL analyst. Return a single SQLite query using only the three supplied tables.'},{'role':'user','content':task}],'temperature':0,'max_tokens':512,'seed':42,'stream':False}
(a.out/'request.json').write_text(json.dumps(req,indent=2))
r={'variant':a.variant,'complete':False,'actual_provider_response':False}
t=time.monotonic()
try:
    call=urllib.request.Request(f'http://127.0.0.1:{a.port}/v1/chat/completions',json.dumps(req).encode(),{'Content-Type':'application/json'})
    with urllib.request.urlopen(call,timeout=150) as h:raw=h.read()
    (a.out/'response.json').write_bytes(raw);resp=json.loads(raw);r['actual_provider_response']=True;r['usage']=resp.get('usage');r['finish_reason']=resp['choices'][0]['finish_reason'];r['inference_sec']=time.monotonic()-t
    sql=extract_sql(resp['choices'][0]['message']['content']);(a.out/'query.sql').write_text(sql+'\n')
    names,rows=query(db,sql);write_csv(a.out/'actual-query.csv',names,rows)
    r['verification']=verify(a.source,a.out/'actual-query.csv');r['complete']=r['verification']['complete']
except Exception as e:r['error']=f'{type(e).__name__}: {e}'
finally:
    r['elapsed_sec']=time.monotonic()-t;(a.out/'result.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
