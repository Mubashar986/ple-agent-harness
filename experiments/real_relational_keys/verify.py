"""Independent original-JSON ground truth; no SQL or model output used to build it."""
import json,sys,csv,decimal,math,hashlib,collections
from pathlib import Path
from decimal import Decimal
D=Decimal
def expected(root):
    docs={}
    protocol=json.loads(Path(__file__).with_name('protocol.json').read_text())
    for n,sha in protocol['source_sha256'].items():
        raw=(root/n).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==sha
        docs[n]=json.loads(raw,parse_float=Decimal)[1]
    meta={x['iso2Code']:x['region']['value'] for x in docs['countries.json']}
    assert len(meta)==len(docs['countries.json'])
    def index(n):
        x={(r['country']['id'],int(r['date'])):r['value'] for r in docs[n]}
        assert len(x)==len(docs[n])
        return x
    p,a=index('population.json'),index('access.json')
    rows={}
    for k in p.keys()|a.keys():
        r=meta.get(k[0])
        pv,av=p.get(k),a.get(k)
        status='aggregate' if r=='Aggregates' else 'missing' if r is None or pv is None or av is None else 'eligible'
        estimate=D(pv)*(1-D(av)/100) if status=='eligible' else None
        rows[k]=(r,pv,av,status,estimate)
    return rows
def verify(source,artifact):
    exp=expected(source)
    with artifact.open(newline='',encoding='utf-8') as f:
        reader=csv.DictReader(f)
        names=['country_id','year','region','population','access_pct','status','estimated_without_access']
        if reader.fieldnames!=names:return {"complete":False,"error":"column contract mismatch","actual_columns":reader.fieldnames}
        raw=list(reader)
    seen=set();errors=[];cells=0;dupes=0;unexpected=0
    for x in raw:
        try:k=(x['country_id'],int(x['year']))
        except Exception: errors.append('invalid key');continue
        if k in seen:dupes+=1;continue
        seen.add(k)
        if k not in exp:unexpected+=1;continue
        r,p,a,s,e=exp[k]
        cases=[(x['region']==(r or ''),'region'),(x['status']==s,'status')]
        for field,value in [('population',p),('access_pct',a),('estimated_without_access',e)]:
            try:
                correct=x[field]=='' if value is None else x[field]!='' and math.isclose(float(x[field]),float(value),rel_tol=1e-12,abs_tol=1e-5)
            except Exception:correct=False
            cases.append((correct,field))
        for ok,field in cases:
            if ok:cells+=1
            else:errors.append(f'{k[0]}/{k[1]} {field} mismatch')
    missing=len(exp.keys()-seen)
    summary={}
    for yr in sorted({k[1] for k in exp}):
        records=[v for k,v in exp.items() if k[1]==yr]
        eligible=[v for v in records if v[3]=='eligible']
        total=sum((D(v[1]) for v in eligible),D(0))
        est=sum((v[4] for v in eligible),D(0))
        summary[str(yr)]={'key_count':len(records),'eligible':len(eligible),'aggregate':sum(v[3]=='aggregate' for v in records),'missing':sum(v[3]=='missing' for v in records),'eligible_population':str(total),'estimated_without_access':str(est),'population_weighted_access_pct':str(100*(1-est/total))}
    return {'complete':not (missing or errors or dupes or unexpected) and len(raw)==len(exp),'expected_keys':len(exp),'actual_rows':len(raw),'missing_keys':missing,'duplicate_keys':dupes,'unexpected_keys':unexpected,'verified_cells':cells,'expected_cells':5*len(exp),'mismatch_count':len(errors),'examples':errors[:8],'independent_annual_summary':summary}
if __name__=='__main__':print(json.dumps(verify(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
