"""Allowlisted tools for actual balanced hydraulic test-rig measurements."""
import argparse,csv,json,hashlib,os,tempfile
from collections import defaultdict
from pathlib import Path
from decimal import Decimal
P=Path(__file__).resolve().parent
SRC=P/'sources'/'cycle_features.csv'
HASH='d8cd88b0d2544589b66d4559e410909abbbca0cac5519a679cd72449891af62b'
METRICS=('motor_wh','flow_liters','temp_c')
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def load():
 if digest(SRC)!=HASH:raise ValueError('source hash mismatch')
 rows=list(csv.DictReader(SRC.open()))
 groups=defaultdict(list); ids=set()
 for r in rows:
  if r['stable_flag']!='0' or r['cycle_id'] in ids:raise ValueError('unstable or duplicate')
  ids.add(r['cycle_id']); key=tuple(int(r[k]) for k in ('valve','pump_leakage','accumulator_bar','cooler'))
  vals=[Decimal(r[m]) for m in METRICS]
  if not all(x.is_finite() for x in vals):raise ValueError('non-finite')
  groups[key].append(vals)
 if len(rows)!=1440 or len(groups)!=144 or set(k[3] for k in groups)!={3,20,100} or set(map(len,groups.values()))!={10}:raise ValueError('coverage mismatch')
 return groups
def mean(rows):
 return [sum(r[i] for r in rows)/len(rows) for i in range(3)]
def as_dict(values):
 return dict(zip(METRICS,[float(round(x,4)) for x in values]))
def dispatch(action,run):
 if not isinstance(action,dict) or set(action)!={'tool','args'} or not isinstance(action['args'],dict):raise ValueError('invalid action')
 t,a=action['tool'],action['args']
 if t=='inspect' and not a:
  g=load()
  return {'selected_cycles':sum(map(len,g.values())),'matched_strata':len(g)//3,'states':[3,20,100],'file_sha256':HASH,
    'variables':{'motor_wh':'motor energy per recorded 60-second cycle (Wh)','flow_liters':'FS1 fluid volume per 60-second cycle (L)','temp_c':'TS1 mean temperature (deg C)'},'stable_flag':0}
 if t=='group_stats' and set(a)=={'cooler'} and type(a['cooler']) is int and a['cooler'] in (3,20,100):
  g=load(); r=[v for k,x in g.items() if k[3]==a['cooler'] for v in x]
  return {'cooler':a['cooler'],'cycles':len(r),**as_dict(mean(r))}
 if t=='matched_contrast' and set(a)=={'left','right'} and a['left'] in (3,20,100) and a['right'] in (3,20,100) and a['left']!=a['right']:
  g=load();strata=sorted(set(k[:3] for k in g));diff=[]
  for k in strata:
   lv,rv=mean(g[k+(a['left'],)]),mean(g[k+(a['right'],)])
   diff.append([x-y for x,y in zip(lv,rv)])
  return {'left':a['left'],'right':a['right'],'matched_strata':len(diff),**as_dict(mean(diff)),'strata_temp_higher':sum(d[2]>0 for d in diff)}
 if t=='write_report' and set(a)=={'report'} and isinstance(a['report'],dict):
  path=run/'report.json';raw=(json.dumps(a['report'],indent=2,allow_nan=False)+'\n').encode()
  if path.exists() or len(raw)>20000:raise ValueError('already written or too large')
  with tempfile.NamedTemporaryFile(dir=run,delete=False) as f:f.write(raw);f.flush();os.fsync(f.fileno());tmp=f.name
  try:os.link(tmp,path)
  finally:os.unlink(tmp)
  if raw!=path.read_bytes():raise ValueError('readback mismatch')
  return {'path':'report.json','bytes':len(raw),'sha256':digest(path),'readback_verified':True}
 raise ValueError('tool or args not allowlisted')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--request',required=True,type=Path);p.add_argument('--run-dir',required=True,type=Path);args=p.parse_args()
 args.run_dir.mkdir(exist_ok=True,parents=True)
 actions=json.loads(args.request.read_text());assert isinstance(actions,list) and 1<=len(actions)<=3
 result=[]
 for op in actions:
  try: result.append({'action':op,'result':dispatch(op,args.run_dir)})
  except (KeyError,TypeError,ValueError,OSError) as e:result.append({'action':op,'error':str(e)})
 with (args.run_dir/'receipts.jsonl').open('a') as f:
  for x in result:f.write(json.dumps(x)+'\n')
 print(json.dumps(result,indent=2))
