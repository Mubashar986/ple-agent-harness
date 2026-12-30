import json
from pathlib import Path
root=Path(__file__).parent
expected=json.loads((root/'oracle.json').read_text())
timings=json.loads((root/'timings.json').read_text())
def flatten(d,prefix=''):
 flat={}
 for k,v in d.items():
  key=prefix+k
  if isinstance(v,dict):flat.update(flatten(v,key+'.'))
  else:flat[key]=v
 return flat
oracle=flatten(expected)
results={}
for model,v in timings.items():
 p=root/'outputs'/(model+'.json')
 if not p.exists():results[model]={**v,'status':v.get('status','unobserved')};continue
 actual=flatten(json.loads(p.read_text()))
 score=sum(k in actual and (abs(actual[k]-w)<=.01 if isinstance(w,(int,float)) and type(actual[k]) in (int,float) else actual[k]==w) for k,w in oracle.items())
 results[model]={**v,'fields_correct':score,'fields_total':len(oracle),'exact_report':score==len(oracle) and set(actual)==set(oracle),'extra_fields':sorted(set(actual)-set(oracle))}
(root/'summary.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps(results,indent=2))
