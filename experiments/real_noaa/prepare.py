"""Extract exact observed July rows without filling missing values."""
import pandas as pd,hashlib,json
from pathlib import Path
root=Path(__file__).parent
import argparse
a=argparse.ArgumentParser()
a.add_argument("--source-dir",type=Path,default=root.parent.parent/"real-data/noaa-ghcn")
src=a.parse_args().source_dir
(root/"sources").mkdir(exist_ok=True)
names=['station','date','element','value','mflag','qflag','sflag','obstime']
expected_hashes={'USW00094728':'d1d09158c868036b86f83987358b72f626340279f4dbe071b756ccecf2b05248','USW00094789':'f03f8b0d3dab515eb30b7ec8f299f192666a2a21fcfa224f5f85e0e2b39ad92b'}
observations={}
for st,h in expected_hashes.items():
 p=src/(st+".csv.gz")
 assert hashlib.sha256(p.read_bytes()).hexdigest()==h
 d=pd.read_csv(p,names=names,dtype=str,keep_default_na=False)
 d=d[d.date.str.startswith('202507') & d.element.isin(['TMAX','TMIN','PRCP'])].copy()
 assert len(d)==93 and not d.duplicated(['date','element']).any()
 assert (d.qflag=='').all() and (d.value!='-9999').all()
 d.value=pd.to_numeric(d.value,errors='raise').astype(int)
 d[['station','date','element','value','mflag','qflag','sflag']].to_csv(root/'sources'/(st+'.csv'),index=False)
 table=d.pivot(index='date',columns='element',values='value').sort_index()
 trace=d[d.element=='PRCP'].set_index('date').mflag.eq('T').astype(int)
 assert table.shape==(31,3) and not table.isna().any().any()
 observations[st]=[{'date':date,'TMAX':int(r.TMAX),'TMIN':int(r.TMIN),'PRCP':int(r.PRCP),'trace':int(trace.loc[date])} for date,r in table.iterrows()]
(root/'observations.json').write_text(json.dumps(observations,indent=2)+'\n')
print('Actual observed records:',[(k,len(v)) for k,v in observations.items()])
for st,rows in observations.items(): 
 print(st, 'day,TMAX,TMIN,PRCP,trace')
 print('\n'.join(','.join(str(r[k]) for k in ['date','TMAX','TMIN','PRCP','trace']) for r in rows))
