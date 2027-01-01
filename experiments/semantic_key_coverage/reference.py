"""Independent original JSON reference and contract verification; no compiler or SQL."""
import csv,hashlib,json,math,sys
from pathlib import Path
from decimal import Decimal
from collections import Counter
def reference(source,dataset):
    cfg=json.loads(Path(__file__).with_name('protocol.json').read_text())['data'][dataset]
    docs={}
    for n,sha in cfg['sha256'].items():
        raw=(source/n).read_bytes();assert hashlib.sha256(raw).hexdigest()==sha
        docs[n]=json.loads(raw,parse_float=Decimal)[1]
    meta={r['iso2Code']:r['region']['value'] for r in docs['countries.json']}
    assert len(meta)==len(docs['countries.json'])
    def idx(side):
        d={}
        for r in docs[side+'.json']:
            k=(r['country']['id'],int(r['date']))
            if r['value'] is not None and meta[k[0]]!='Aggregates':
                assert k not in d;d[k]=r['value']
        return d
    l,r=idx('left'),idx('right')
    return {k:(meta[k[0]],l.get(k),r.get(k),'both' if k in l and k in r else 'left_only' if k in l else 'right_only') for k in l.keys()|r.keys()}
def verify(source,dataset,artifact):
    exp=reference(source,dataset)
    with artifact.open(newline='',encoding='utf-8') as f:
        rd=csv.DictReader(f)
        if rd.fieldnames!=['country_id','year','region','left_value','right_value','status']:return {'complete':False,'error':'column contract mismatch','actual_columns':rd.fieldnames,'expected_keys':len(exp),'expected_cells':len(exp)*4}
        rows=list(rd)
    seen=set();keys=[];errors=[];dupes=unexpected=correct=0;status=Counter()
    for x in rows:
        try:k=(x['country_id'],int(x['year']))
        except Exception:errors.append('invalid key');continue
        keys.append(k);status[x['status']]+=1
        if k in seen:dupes+=1;continue
        seen.add(k)
        if k not in exp:unexpected+=1;continue
        region,l,r,s=exp[k];checks=[('region',x['region']==region),('status',x['status']==s)]
        for field,v in [('left_value',l),('right_value',r)]:
            try:ok=x[field]=='' if v is None else x[field]!='' and math.isclose(float(x[field]),float(v),rel_tol=1e-12,abs_tol=1e-10)
            except Exception:ok=False
            checks.append((field,ok))
        for field,ok in checks:
            if ok:correct+=1
            else:errors.append(f'{k[0]}/{k[1]} {field} mismatch')
    missing=exp.keys()-seen;ordered=keys==sorted(keys)
    return {'complete':not (missing or errors or dupes or unexpected) and ordered and len(rows)==len(exp),'expected_keys':len(exp),'actual_rows':len(rows),'verified_cells':correct,'expected_cells':len(exp)*4,'missing_keys':len(missing),'duplicate_keys':dupes,'unexpected_keys':unexpected,'mismatch_count':len(errors),'ordered':ordered,'actual_status_counts':dict(status),'expected_status_counts':dict(Counter(v[3] for v in exp.values())),'missing_by_status':dict(Counter(exp[k][3] for k in missing)),'examples':errors[:8]}
if __name__=='__main__':print(json.dumps(verify(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])),indent=2,sort_keys=True))
