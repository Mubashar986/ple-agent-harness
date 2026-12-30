"""Independent grade of actual persisted artifact and receipt."""
import json,hashlib,argparse
from pathlib import Path
P=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--run-dir',type=Path,required=True);a=p.parse_args()
def flatten(x,pre=''):
 out={}
 for k,v in x.items():
  if isinstance(v,dict):out.update(flatten(v,pre+k+'.'))
  else:out[pre+k]=v
 return out
q=a.run_dir/'report.json'
expected=flatten(json.loads((P/'oracle.json').read_text()))
actual=flatten(json.loads(q.read_text())) if q.exists() else {}
ok={k:(k in actual and type(actual[k]) in (int,float) and abs(actual[k]-v)<0.00005) for k,v in expected.items()}
receipts=[json.loads(x) for x in (a.run_dir/'receipts.jsonl').read_text().splitlines()]
writes=[r for r in receipts if r['action']['tool']=='write_report' and 'result' in r]
sha=hashlib.sha256(q.read_bytes()).hexdigest() if q.exists() else None
verified=len(writes)==1 and writes[0]['result']['sha256']==sha and writes[0]['result']['readback_verified'] is True
print(json.dumps({'correct_fields':sum(ok.values()),'fields_total':len(expected),'wrong_fields':[k for k,v in ok.items() if not v],'tool_calls':len(receipts),'tool_successes':sum('result' in r for r in receipts),'verified_write':verified,'report_sha256':sha,'exact_report':all(ok.values()) and set(expected)==set(actual),'passed':verified and all(ok.values()) and set(expected)==set(actual)},indent=2))
