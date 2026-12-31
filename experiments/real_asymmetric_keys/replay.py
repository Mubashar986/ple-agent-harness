"""Replay actual recorded SQL against authentic source; not new inference."""
import argparse,json,tempfile,hashlib
from pathlib import Path
from relational import load_sources,create_db,extract_sql,query,write_csv
from verify import verify
p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('root',type=Path);a=p.parse_args()
out=[]
for r in sorted(a.root.iterdir()):
    if not (r/'result.json').is_file() or not (r/'query.sql').is_file():continue
    old=json.loads((r/'result.json').read_text());db=create_db(load_sources(a.source))
    rec={'run':r.name,'replay_only':True}
    try:
        names,rows=query(db,extract_sql((r/'query.sql').read_text()))
        with tempfile.TemporaryDirectory() as t:
            dest=Path(t)/'out.csv';write_csv(dest,names,rows);v=verify(a.source,dest)
            rec['complete']=v['complete'];rec['actual_artifact_sha256']=hashlib.sha256(dest.read_bytes()).hexdigest()
            assert old.get('verification')==v and (r/'actual-query.csv').read_bytes()==dest.read_bytes()
    except (AssertionError,KeyboardInterrupt):raise
    except Exception as e:
        rec['complete']=False;rec['error']=f'{type(e).__name__}: {str(e)[:240]}';assert rec['error']==old.get('error')
    assert rec['complete']==old['complete'];out.append(rec)
print(json.dumps(out,indent=2,sort_keys=True))
