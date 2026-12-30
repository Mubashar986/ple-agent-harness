"""Independent pandas ground truth; not sent to model."""
import pandas as pd, hashlib, json
from pathlib import Path
root=Path(__file__).resolve().parent
stations=['USW00094728','USW00094789']
rows={}; report={}
for s in stations:
 p=root/'sources'/(s+'.csv')
 d=pd.read_csv(p,dtype={'date':str},keep_default_na=False)
 assert len(d)==1095 and not d.duplicated(['date','element']).any() and (d.qflag=='').all()
 t=d.pivot(index='date',columns='element',values='value')
 t['trace']=d[d.element=='PRCP'].set_index('date').mflag.eq('T')
 t['cdd20']=(t.TMAX+t.TMIN-360).clip(lower=0)
 t['wet']=t.PRCP.ge(10)
 t['month']=t.index.str[4:6].astype(int)
 rows[s]=t
 def calc(x):
  return {'days':len(x),'cdd18':float(x.cdd20.sum()/20),'precip_mm':float(x.PRCP.sum()/10),'wet_days':int(x.wet.sum()),'trace_days':int(x.trace.sum())}
 report[s]={'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),**calc(t)}
a,b=(rows[s] for s in stations)
delta=(a.groupby('month').cdd20.sum()-b.groupby('month').cdd20.sum()).abs()
assert int((delta==delta.max()).sum())==1
m=int(delta.idxmax())
report.update(matched_days=len(a.index.intersection(b.index)),joint_wet_days=int((a.wet&b.wet).sum()),
 max_abs_monthly_cdd_difference={'month':m,'cdd18_difference':float(delta.max()/20),
 'higher_station':max(stations,key=lambda s:rows[s].loc[rows[s].month==m,'cdd20'].sum())})
(root/'oracle.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
