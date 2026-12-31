"""Replay every actual recorded query and typed compiler output; not new inference."""
import hashlib,json,sys,tempfile
from pathlib import Path
from engine import *
from verify import verify
source,root=map(Path,sys.argv[1:3]);out=[]
for p in sorted(root.iterdir()):
    if not (p/'result.json').is_file():continue
    old=json.loads((p/'result.json').read_text());d=old['dataset'];src=source/d
    rec={'run':p.name,'dataset':d,'variant':old['variant'],'replay_only':True}
    if not (p/'query.sql').is_file():
        rec['no_query_to_replay']=True;rec['complete']=False;out.append(rec);continue
    sql=(p/'query.sql').read_text()
    if old.get('host_compiled'):
        assert compile_plan(json.loads((p/'plan.json').read_text()))+'\n'==sql
    db=create_db(load_sources(src,d),d)
    try:
        names,rows=query(db,extract_sql(sql))
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/'artifact.csv';write_csv(f,names,rows);v=verify(src,d,f)
            assert old.get('verification')==v and f.read_bytes()==(p/'actual-query.csv').read_bytes()
            rec['complete']=v['complete'];rec['artifact_sha256']=hashlib.sha256(f.read_bytes()).hexdigest()
    except AssertionError:raise
    except Exception as e:
        rec['complete']=False;rec['error']=f'{type(e).__name__}: {str(e)[:250]}';assert rec['error']==old.get('error')
    assert rec['complete']==old['complete'];out.append(rec)
print(json.dumps(out,indent=2,sort_keys=True))
