"""Replay genuine Gemini AI Studio responses, original real WDI sources.
This is a deterministic execution replay, not a model inference driver.
"""
import argparse,hashlib,json,time,sqlite3
from pathlib import Path
from engine import load_sources,create_db,profile,parse_plan,compile_plan,query,write_csv,extract_sql
from verify import verify
ORDER=[('control','direct'),('control','typed'),('holdout','typed'),('holdout','direct')]
def main():
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    base=Path(__file__).parent
    results={}
    for dataset,variant in ORDER:
        tag=f'{dataset}-{variant}'
        db=create_db(load_sources(a.source/dataset,dataset),dataset)
        facts=profile(db);start=time.monotonic()
        r={'dataset':dataset,'variant':variant,'profile':facts,'host_compiled':variant=='typed','complete':False}
        try:
            if variant=='typed':
                plan=parse_plan((base/f'{tag}.json').read_text())
                r['plan']=plan;sql=compile_plan(plan)
            else:sql=extract_sql((base/f'{tag}.sql').read_text())
            (a.out/f'{tag}-executed.sql').write_text(sql+'\n')
            names,rows=query(db,sql)
            path=a.out/f'{tag}.csv'
            write_csv(path,names,rows)
            v=verify(a.source/dataset,dataset,path)
            r.update(verification=v,complete=v['complete'],csv_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        except Exception as e:r['error']=f'{type(e).__name__}: {str(e)[:250]}'
        finally:
            r['execution_seconds']=time.monotonic()-start;db.close()
        results[tag]=r
    paired={d:(a.out/f'{d}-direct.csv').exists() and (a.out/f'{d}-typed.csv').exists() and
            (a.out/f'{d}-direct.csv').read_bytes()==(a.out/f'{d}-typed.csv').read_bytes() for d in ('control','holdout')}
    out={'sqlite_version':sqlite3.sqlite_version,'results':results,'pair_identical':paired}
    (a.out/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))
    assert all(x['complete'] for x in results.values())
if __name__=='__main__':main()
