"""Recover original observed 2025 source subsets from NOAA GHCN-Daily archives."""
import argparse, hashlib
from pathlib import Path
import pandas as pd
from engine import STATIONS
p=argparse.ArgumentParser();p.add_argument('--source-dir',required=True,type=Path);p.add_argument('--out-dir',required=True,type=Path);args=p.parse_args()
cols=['station','date','element','value','mflag','qflag','sflag','obstime']
archive_hash={'USW00094728':'d1d09158c868036b86f83987358b72f626340279f4dbe071b756ccecf2b05248','USW00094789':'f03f8b0d3dab515eb30b7ec8f299f192666a2a21fcfa224f5f85e0e2b39ad92b'}
args.out_dir.mkdir(parents=True,exist_ok=True)
for station, expected in STATIONS.items():
 source=args.source_dir/(station+'.csv.gz')
 assert hashlib.sha256(source.read_bytes()).hexdigest()==archive_hash[station], 'original archive changed'
 d=pd.read_csv(source,names=cols,dtype=str,keep_default_na=False)
 d=d[d.date.str.startswith('2025')&d.element.isin(['TMAX','TMIN','PRCP'])].copy()
 assert len(d)==1095 and not d.duplicated(['date','element']).any()
 assert (d.qflag=='').all() and (d.value!='-9999').all()
 f=args.out_dir/(station+'.csv')
 d[cols[:-1]].to_csv(f,index=False)
 assert hashlib.sha256(f.read_bytes()).hexdigest()==expected
 print(station,len(d),expected)
