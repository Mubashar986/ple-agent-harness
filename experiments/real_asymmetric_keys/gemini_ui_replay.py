"""Re-execute two actual Gemini UI responses against the same pinned WDI snapshot.
Not native API inference; no synthetic data or local LLM.
"""
import argparse,hashlib,json,time,sqlite3
from pathlib import Path
from relational import load_sources,create_db,profile,query,write_csv,extract_sql
from verify import verify

def main():
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    base=Path(__file__).parent
    docs=load_sources(a.source)
    results={}
    facts=None
    for variant in ('schema','profile'):
        db=create_db(docs)
        facts=profile(db)
        sql=extract_sql((base/f'{variant}.sql').read_text())
        start=time.monotonic()
        names,rows=query(db,sql)
        path=a.out/f'{variant}.csv'
        write_csv(path,names,rows)
        verification=verify(a.source,path)
        results[variant]={'verified':verification,'execution_seconds':time.monotonic()-start,
                          'csv_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
        db.close()
    r={'sqlite_version':sqlite3.sqlite_version,'profile':facts,'results':results,
       'identical_csv':(a.out/'schema.csv').read_bytes()==(a.out/'profile.csv').read_bytes()}
    (a.out/'verification.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(r,indent=2))
    assert all(x['verified']['complete'] for x in results.values())
if __name__=='__main__':main()
