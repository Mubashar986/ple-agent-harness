from pathlib import Path
import json,csv,hashlib
P=Path(__file__).parent
headers='period total_all power_sector commercial industrial natural_gas solar pumped_storage'.split()
periods=[f'2025-{i:02}' for i in range(1,13)]+['2025-total']
def schema(x):
    return type(x)==list and len(x)==13 and all(type(row)==list and len(row)==8 and row[0]==p and all(type(v)==int for v in row[1:]) for row,p in zip(x,periods))
def oracle():
    p=P/'oracle.csv'
    assert hashlib.sha256(p.read_bytes()).hexdigest()=='e6823a97ec4ee3d693752f1e0fc44f2402613254e788bfc5d3010b24c1a5b71d'
    with p.open() as f:
        reader=csv.reader(f); assert next(reader)==headers
        rows=[[r[0],*map(int,r[1:])] for r in reader]
    assert schema(rows); return rows
def recover_duplicate_or_reject(text):
    # Post-hoc adapter, invented only after observing actual malformed answer.
    # Accept only >=2 identical, schema-valid complete arrays; never choose among conflicts.
    if len(text)>20000: return None,0
    d=json.JSONDecoder(); found=[]; pos=0
    while pos<len(text):
        i=text.find('[',pos)
        if i<0: break
        try: obj,end=d.raw_decode(text,i)
        except ValueError: pos=i+1; continue
        pos=end
        if schema(obj): found.append(obj)
    if len(found)>=2 and all(x==found[0] for x in found):
        return found[0],len(found)
    return None,len(found)
def evaluate(name):
    expected=oracle(); raw=(P/(name+'.txt')).read_text()
    out=P/'outputs'/name; out.mkdir(parents=True,exist_ok=True)
    info={'raw_sha256':hashlib.sha256((P/(name+'.txt')).read_bytes()).hexdigest(),'expected_fields':104}
    try:
        a=json.loads(raw)
        info.update(strict_json=True,strict_schema=schema(a))
    except ValueError as e:
        a=None;info.update(strict_json=False,strict_schema=False,parse_error=str(e))
    if not info['strict_schema']:
        a,n=recover_duplicate_or_reject(raw)
        info.update(recovery_candidates=n,recovered=a is not None)
    else: info['recovered']=False
    diffs=[];match=0
    if a is not None and schema(a):
        for x,y in zip(a,expected):
            for col,got,want in zip(headers,x,y):
                if type(got)==type(want) and got==want: match+=1
                else: diffs.append({'period':y[0],'field':col,'got':got,'expected':want})
        info.update(content_fields_correct=match,discrepancies=diffs)
    else: info.update(content_fields_correct=0,discrepancies=None)
    info['strict_pass']=info['strict_schema'] and match==104
    info['recovered_pass']=info['recovered'] and match==104
    if info['strict_pass'] or info['recovered_pass']:
        rr=[[r[0],*r[1:],r[1]-sum(r[2:5])] for r in a]
        with (out/'report.csv').open('w',newline='') as f:
            w=csv.writer(f,lineterminator='\n');w.writerow(headers+['sector_residual']);w.writerows(rr)
        info['sector_residuals']=[r[-1] for r in rr]
        info['report_sha256']=hashlib.sha256((out/'report.csv').read_bytes()).hexdigest()
    (out/'checks.json').write_text(json.dumps(info,indent=2)+'\n')
    return info
if __name__=='__main__':
    for n in ['hydrogen','helium']: print(n,json.dumps(evaluate(n)))
