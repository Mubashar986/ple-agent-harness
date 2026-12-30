"""Grade actual recorded file and receipts against independently computed oracle."""
import json, hashlib, argparse
from pathlib import Path
root=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--run-dir',type=Path,default=root/'outputs/run');args=p.parse_args()
expected=json.loads((root/'oracle.json').read_text())
def flatten(x,prefix=''):
 out={}
 for k,v in x.items():
  if isinstance(v,dict):out.update(flatten(v,prefix+k+'.'))
  else:out[prefix+k]=v
 return out
a=flatten(expected); file=args.run_dir/'report.json'
b=flatten(json.loads(file.read_text())) if file.exists() else {}
def same(v,w):
 return type(v) in (int,float) and type(w) in (int,float) and abs(v-w)<=0.01 if type(v) in (int,float) else type(v) is type(w) and v==w
score=sum(k in b and same(v,b[k]) for k,v in a.items())
receipts=[json.loads(x) for x in (args.run_dir/'receipts.jsonl').read_text().splitlines()]
success=[r for r in receipts if 'result' in r]
writes=[r for r in success if r['action']['tool']=='write_report']
digest=hashlib.sha256(file.read_bytes()).hexdigest() if file.exists() else None
receipt_ok=len(writes)==1 and writes[0]['result'].get('readback_verified') is True and writes[0]['result'].get('sha256')==digest
report={'fields_correct':score,'fields_total':len(a),'exact_report':score==len(a) and set(a)==set(b),'actual_tool_requests':len(receipts),'successful_tool_requests':len(success),'verified_write':receipt_ok,'report_sha256':digest,'passed':score==len(a) and set(a)==set(b) and receipt_ok}
print(json.dumps(report,indent=2))
