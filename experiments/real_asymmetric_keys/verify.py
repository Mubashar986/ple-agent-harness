"""Independent reference from original JSON: no SQL dependency."""
import csv,json,hashlib,math,sys
from pathlib import Path
from decimal import Decimal
from collections import Counter
def reference(root):
    cfg=json.loads(Path(__file__).with_name('protocol.json').read_text())
    docs={}
    for name,sha in cfg['source_sha256'].items():
        raw=(root/name).read_bytes();assert hashlib.sha256(raw).hexdigest()==sha
        docs[name]=json.loads(raw,parse_float=Decimal)[1]
    meta={r['iso2Code']:r['region']['value'] for r in docs['countries.json']}
    assert len(meta)==len(docs['countries.json'])
    def idx(n):
        out={}
        for r in docs[n]:
            k=(r['country']['id'],int(r['date']))
            if r['value'] is not None and meta[k[0]]!='Aggregates':
                assert k not in out;out[k]=r['value']
        return out
    left,right=idx('loss.json'),idx('renewable.json')
    ref={}
    for k in left.keys()|right.keys():
        ref[k]=(meta[k[0]],left.get(k),right.get(k),'both' if k in left and k in right else 'loss_only' if k in left else 'renewable_only')
    return ref
def verify(root,artifact):
    exp=reference(root)
    with artifact.open(newline='',encoding='utf-8') as f:
        rd=csv.DictReader(f);names=['country_id','year','region','loss_pct','renewable_pct','status']
        if rd.fieldnames!=names:return {'complete':False,'error':'column contract mismatch','actual_columns':rd.fieldnames}
        rows=list(rd)
    seen=set();keys=[];errors=[];dupes=0;unexpected=0;correct=0;status_actual=Counter()
    for x in rows:
        try:k=(x['country_id'],int(x['year']))
        except Exception:errors.append('invalid key');continue
        keys.append(k);status_actual[x['status']]+=1
        if k in seen:dupes+=1;continue
        seen.add(k)
        if k not in exp:unexpected+=1;continue
        region,l,r,s=exp[k]
        checks=[('region',x['region']==region),('status',x['status']==s)]
        for key,v in [('loss_pct',l),('renewable_pct',r)]:
            try:ok=x[key]=='' if v is None else x[key]!='' and math.isclose(float(x[key]),float(v),rel_tol=1e-12,abs_tol=1e-10)
            except Exception:ok=False
            checks.append((key,ok))
        for field,ok in checks:
            if ok:correct+=1
            else:errors.append(f'{k[0]}/{k[1]} {field} mismatch')
    missing=exp.keys()-seen;missing_status=Counter(exp[k][3] for k in missing)
    ordered=keys==sorted(keys)
    annual={}
    for y in sorted({k[1] for k in exp}):
        annual[str(y)]=dict(Counter(v[3] for k,v in exp.items() if k[1]==y))
    return {'complete':not (missing or errors or dupes or unexpected) and ordered and len(rows)==len(exp),'expected_keys':len(exp),'actual_rows':len(rows),'missing_keys':len(missing),'duplicate_keys':dupes,'unexpected_keys':unexpected,'verified_cells':correct,'expected_cells':len(exp)*4,'mismatch_count':len(errors),'ordered':ordered,'actual_status_counts':dict(status_actual),'missing_by_status':dict(missing_status),'examples':errors[:8],'independent_annual_coverage':annual}
if __name__=='__main__':print(json.dumps(verify(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,sort_keys=True))
