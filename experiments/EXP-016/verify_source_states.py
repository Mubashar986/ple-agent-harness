"""Scoped deterministic source-evidence supplement. No new model inference."""
import hashlib, json, re, subprocess
from pathlib import Path
from evaluate import KEYS, unique, reject_constant

ROOT=Path(__file__).resolve().parent
PDF=ROOT/'source/26septvt.pdf'
EXPECTED='bb19d8ed7226982052cec4213802b5a14bf865e8c35ff24aba372e97dc8e4834'
TOKEN=re.compile(r'-|[-+]?\d[\d,]*(?:\.\d+)?')
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def source_row(page,state):
    t=subprocess.check_output(['pdftotext','-f',str(page),'-l',str(page),'-layout',str(PDF),'-'],text=True)
    if not all(x in t for x in ('Region and State','Vehicle-Miles','Subtotal','TOTALS',f'Table - {page-1}.')):
        raise ValueError('unrecognized table: abstain')
    matches=[l for l in t.splitlines() if re.match(r'^\s*'+re.escape(state)+r'\s{2,}',l)]
    if len(matches)>1: raise ValueError('ambiguous row')
    if not matches:
        return {'page':page,'state':state,'row_status':'not_printed','fields':{k:{'status':'row_absent','value':None} for k in KEYS}}
    tokens=matches[0].strip()[len(state):].split()
    if len(tokens)!=8 or not all(TOKEN.fullmatch(x) for x in tokens):
        raise ValueError('ambiguous cells: abstain')
    fields={}
    for i,(k,v) in enumerate(zip(KEYS,tokens)):
        if v=='-':
            if i not in (0,4): raise ValueError('unexpected dash: abstain')
            fields[k]={'status':'printed_dash','value':None}
        else:
            fields[k]={'status':'printed_numeric','value':float(v.replace(',','')) if i in (3,7) else int(v.replace(',',''))}
    return {'page':page,'state':state,'row_status':'printed','fields':fields}
def run():
    assert sha(PDF)==EXPECTED
    controls={f'{p}:{s}':source_row(p,s) for p,s in [(4,'District of Columbia'),(5,'District of Columbia'),(4,'Utah'),(5,'Utah'),(5,'South Dakota')]}
    absent=controls['4:District of Columbia']; zero=controls['5:District of Columbia']; dash=controls['5:Utah']
    assert absent['row_status']=='not_printed' and all(f=={'status':'row_absent','value':None} for f in absent['fields'].values())
    assert zero['fields']['sep_pct']=={'status':'printed_numeric','value':0.0}
    assert dash['fields']['sep_stations']=={'status':'printed_dash','value':None}
    assert [f['value'] for f in dash['fields'].values()]==[None,1708,1665,2.6,98,1702,1700,0.1]
    checks={}
    for arm in ('direct','structured'):
        path=ROOT/(arm+'.json')
        rows=json.loads(path.read_text(),object_pairs_hook=unique,parse_constant=reject_constant)['rows']
        mismatches=[]; n=0; zeros=0
        for r in rows:
            evidence=source_row(r['page'],r['state'])
            for k,v in zip(KEYS,r['values']):
                f=evidence['fields'][k]; n+=1
                if v!=f['value']: mismatches.append({'page':r['page'],'state':r['state'],'field':k,'expected':f,'actual':v})
                elif f['status']=='printed_numeric' and v==0: zeros+=1
        checks[arm]={'capture_sha256':sha(path),'cells':n,'correct':n-len(mismatches),'real_zero_cells_preserved':zeros,'mismatches':mismatches,'verdict':'quarantine' if mismatches else 'accept scoped source evidence'}
    assert checks['direct']['correct']==264 and checks['structured']['correct']==256
    return {'scope':'actual source rows and frozen captured responses only; no new model calls, no official PLE artifact','pdf_sha256':EXPECTED,'controls':controls,'captured_response_checks':checks,'limitation':'Utah and South Dakota are source-only controls, not requested in either model response. This parser applies only to pinned text-layer report; unknown layouts require abstention. No value rewriting or inference about unavailable underlying traffic data.'}
if __name__=='__main__': print(json.dumps(run(),indent=2))
