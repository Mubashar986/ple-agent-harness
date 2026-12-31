"""Independent audit from source labels and saved predictions, no refitting/test tuning."""
import argparse,csv,hashlib,json,math
from pathlib import Path
P=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--run-dir',required=True,type=Path);a=p.parse_args();r=a.run_dir
source={int(x['row_id']):x for x in csv.DictReader((P/'sources/data.csv').open())}
def metric(path,split,col):
 rows=list(csv.DictReader(path.open()))
 ids={int(x['row_id']) for x in rows}
 assert len(ids)==len(rows) and ids=={i for i,x in source.items() if x['split']==split}
 errors=[float(source[int(x['row_id'])]['PE'])-float(x[col]) for x in rows]
 return {'mae_mw':round(math.fsum(map(abs,errors))/len(errors),6),'rmse_mw':round(math.sqrt(math.fsum(x*x for x in errors)/len(errors)),6)}
val={m:metric(r/(m+'_validation_predictions.csv'),'validation','prediction')['rmse_mw'] for m in ('mean','ols','rf','hgb')}
winner=min(val,key=lambda m:(val[m],m))
sel=json.loads((r/'selection.json').read_text()); report=json.loads((r/'report.json').read_text())
expected={'selected':winner,'validation_rmse_mw':val,'test_rows':sum(x['split']=='test' for x in source.values()),'selected_test':metric(r/'test_predictions.csv','test','selected_prediction'),'mean_test':metric(r/'test_predictions.csv','test','mean_prediction'),'selection_sha256':hashlib.sha256((r/'selection.json').read_bytes()).hexdigest()}
def flatten(x,base=''):
 return {k:v for k,v in ((k,v) for field,value in x.items() for k,v in (flatten(value,base+field+'.').items() if isinstance(value,dict) else [(base+field,value)]))}
e,f=flatten(expected),flatten(report)
checks={k:k in f and f[k]==v for k,v in e.items()}
receipts=[json.loads(x) for x in (r/'receipts.jsonl').read_text().splitlines()]
writes=[x for x in receipts if x['action']['tool']=='write_report' and 'result' in x]
verified=len(writes)==1 and writes[0]['result']['sha256']==hashlib.sha256((r/'report.json').read_bytes()).hexdigest()
print(json.dumps({'correct_fields':sum(checks.values()),'total_fields':len(checks),'wrong_fields':[k for k,v in checks.items() if not v],'exact_report':report==expected,'choice_correct':sel['chosen']==winner,'tool_requests':len(receipts),'successful':sum('result' in x for x in receipts),'verified_write':verified,'passed':report==expected and sel['chosen']==winner and verified,'independent_expected':expected},indent=2))
