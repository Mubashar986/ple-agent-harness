"""Bounded real-data calculator for quality-screened NOAA station observations."""
import csv,hashlib,json,re
from decimal import Decimal
from pathlib import Path
def summarize(path:Path,base:int=18):
 if type(base) is not int or not -30<=base<=40:raise ValueError("unsupported base")
 raw=path.read_bytes()
 rows={}
 for r in csv.DictReader(raw.decode().splitlines()):
  if r['element'] not in {'TMAX','TMIN','PRCP'} or r['qflag'] or r['value']=='-9999':
   continue
  date=r['date']
  if not re.fullmatch(r'202507\d{2}',date):raise ValueError("unexpected date")
  group=rows.setdefault(date,{})
  if r['element'] in group:raise ValueError("duplicate")
  group[r['element']]=(int(r['value']),r['mflag'])
 valid={d:v for d,v in rows.items() if set(v)=={'TMAX','TMIN','PRCP'}}
 cdd=Decimal(0);rain=Decimal(0);wet=trace=0
 for date,v in valid.items():
  hi,lo,p=(v[k][0] for k in ['TMAX','TMIN','PRCP'])
  if hi<lo or p<0:raise ValueError("invalid physical order")
  cdd+=max(Decimal(0),Decimal(hi+lo)/20-Decimal(base))
  rain+=Decimal(p)/10
  wet+=p>=10
  trace+=v['PRCP'][1]=='T'
 return {"days":len(valid),"cdd18":float(cdd),"precip_mm":float(rain),"wet_days":wet,"trace_days":trace,
 "source_sha256":hashlib.sha256(raw).hexdigest()}
if __name__=="__main__":
 import argparse
 a=argparse.ArgumentParser();a.add_argument("--source",required=True);x=a.parse_args()
 print(json.dumps(summarize(Path(x.source)),indent=2))
