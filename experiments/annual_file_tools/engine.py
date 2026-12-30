"""Real scoped file tools for an annual NOAA station report."""
import csv, json, hashlib, calendar, os, tempfile
from pathlib import Path
from datetime import datetime
from decimal import Decimal
ROOT=Path(__file__).resolve().parent
SOURCES=ROOT/'sources'
STATIONS={'USW00094728':'c4f8b3534d95bbac2999fb2d6676e3fc26213bc1c59bc610c8156921b8230803','USW00094789':'9ece3d2807e848d289554975f1e3741754de0ecdb36d1c232a518b5851867e32'}
ELEMENTS={'TMAX','TMIN','PRCP'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(station):
 if station not in STATIONS:raise ValueError('unknown station')
 path=SOURCES/(station+'.csv')
 if sha(path)!=STATIONS[station]:raise ValueError('source hash mismatch')
 data={}
 with path.open() as f:
  for r in csv.DictReader(f):
   if r['station']!=station or r['element'] not in ELEMENTS or r['qflag'] or r['value']=='-9999':raise ValueError('invalid record')
   d=datetime.strptime(r['date'],'%Y%m%d').date()
   if d.year!=2025:raise ValueError('year')
   k=(d,r['element'])
   if k in data:raise ValueError('duplicate observation')
   data[k]=(int(r['value']),r['mflag'])
 ds=sorted({d for d,e in data})
 if len(ds)!=365 or len(data)!=1095 or set(data)!={(d,e) for d in ds for e in ELEMENTS}:raise ValueError('incomplete')
 return {d:{e:data[d,e] for e in ELEMENTS} for d in ds}
def summary(records):
 cdd=Decimal(0);rain=Decimal(0);wet=trace=0
 for r in records:
  hi,lo,p=(r[k][0] for k in ('TMAX','TMIN','PRCP'))
  if hi<lo or p<0:raise ValueError('physical order')
  cdd+=max(Decimal(0),Decimal(hi+lo)/20-18)
  rain+=Decimal(p)/10
  wet+=p>=10
  trace+=r['PRCP'][1]=='T'
 return {'days':len(records),'cdd18':float(cdd),'precip_mm':float(rain),'wet_days':wet,'trace_days':trace}
def station(st):
 data=load(st)
 return {'station':st,'source_sha256':STATIONS[st],'annual':summary(list(data.values())),
         'monthly':[{'month':m,**summary([r for d,r in data.items() if d.month==m])} for m in range(1,13)]}
def joint():
 a,b=(load(s) for s in STATIONS)
 dates=set(a)&set(b)
 return {'matched_days':len(dates),'joint_wet_days':sum(a[d]['PRCP'][0]>=10 and b[d]['PRCP'][0]>=10 for d in dates)}
def dispatch(action, run_dir):
 if not isinstance(action,dict) or set(action)!={'tool','args'} or not isinstance(action['args'],dict):raise ValueError('invalid action')
 t,ar=action['tool'],action['args']
 if t=='station_summary' and set(ar)=={'station'}:return station(ar['station'])
 if t=='matched_days' and not ar:return joint()
 if t=='write_report' and set(ar)=={'report'} and isinstance(ar['report'],dict):
  p=run_dir/'report.json'
  if p.exists():raise ValueError('report already exists')
  raw=(json.dumps(ar['report'],indent=2,allow_nan=False)+'\n').encode()
  if len(raw)>20000:raise ValueError('report too large')
  with tempfile.NamedTemporaryFile(dir=run_dir,delete=False) as f:
   f.write(raw);f.flush();os.fsync(f.fileno());tmp=f.name
  try:os.link(tmp,p)
  finally:os.unlink(tmp)
  if p.read_bytes()!=raw:raise ValueError('readback mismatch')
  return {'path':'report.json','bytes':len(raw),'sha256':sha(p),'readback_verified':True}
 raise ValueError('tool or args not allowlisted')
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser()
 p.add_argument('--request',type=Path,required=True)
 p.add_argument('--run-dir',type=Path,required=True)
 a=p.parse_args()
 a.run_dir.mkdir(parents=True,exist_ok=True)
 action=json.loads(a.request.read_text())
 if not isinstance(action,list) or not 1<=len(action)<=2:raise ValueError('expected list, max two calls')
 outputs=[]
 for op in action:
  try:outputs.append({'action':op,'result':dispatch(op,a.run_dir)})
  except (ValueError,TypeError,KeyError,OSError) as e:outputs.append({'action':op,'error':str(e)})
 with (a.run_dir/'receipts.jsonl').open('a') as f:
  for o in outputs:f.write(json.dumps(o)+'\n')
 print(json.dumps(outputs,indent=2))
