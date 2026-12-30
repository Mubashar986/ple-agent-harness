"""Independent calculation from original measured matrices, never sent to model."""
import zipfile, hashlib, json, argparse
from pathlib import Path
import numpy as np, pandas as pd
P=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--archive',required=True,type=Path);args=p.parse_args()
assert hashlib.sha256(args.archive.read_bytes()).hexdigest()=='24128aad2ee45eea7e6b63ebbd9992cdf25d0483a2cebefbfc13bc69079af1f2'
with zipfile.ZipFile(args.archive) as z:
    prof=pd.read_csv(z.open('profile.txt'),sep='\t',header=None,names=['cooler','valve','pump','accum','stable'])
    prof['idx']=np.arange(len(prof))
    sel=prof[prof.stable==0].groupby(['cooler','valve','pump','accum'],sort=False).head(10).copy()
    assert len(sel)==1440
    for src,m,denom in [('EPS1','motor_wh',360000),('FS1','flow_liters',600),('TS1','temp_c',60)]:
        raw=np.loadtxt(z.open(src+'.txt'),dtype=float)
        # Rectangular integration independently from raw sums.
        sel[m]=raw[sel.idx.to_numpy()].sum(axis=1)/denom
report={'cycles':int(len(sel)),'matched_strata':len(sel[['valve','pump','accum']].drop_duplicates()),'states':{}}
metrics=['motor_wh','flow_liters','temp_c']
for cool,g in sel.groupby('cooler'):
    report['states'][str(cool)]={'cycles':len(g),**{name:round(float(g[name].mean()),4) for name in metrics}}
means=sel.groupby(['valve','pump','accum','cooler'])[metrics].mean().unstack('cooler')
delta=means.xs(3,level=1,axis=1)-means.xs(100,level=1,axis=1)
report['contrast_3_minus_100']={**{name:round(float(delta[name].mean()),4) for name in metrics},'strata_temp_higher':int((delta.temp_c>0).sum())}
(P/'oracle.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
