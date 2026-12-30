"""Extract real cycle features; retain original cycle indices and source hashes."""
import argparse, hashlib, csv, zipfile, json
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
ARCHIVE_SHA='24128aad2ee45eea7e6b63ebbd9992cdf25d0483a2cebefbfc13bc69079af1f2'
p=argparse.ArgumentParser();p.add_argument('--archive',required=True,type=Path);args=p.parse_args()
assert hashlib.sha256(args.archive.read_bytes()).hexdigest()==ARCHIVE_SHA
with zipfile.ZipFile(args.archive) as z:
    profile=np.loadtxt(z.open('profile.txt'),dtype=np.int64)
    assert profile.shape==(2205,5)
    groups={}
    for i,(cool,valve,pump,accum,stable) in enumerate(profile):
        if stable==0:groups.setdefault((int(valve),int(pump),int(accum),int(cool)),[]).append(i)
    assert len(groups)==144 and min(map(len,groups.values()))==10
    picks=sorted(i for ix in groups.values() for i in ix[:10])
    assert len(picks)==1440 and len(set(picks))==1440
    outputs={};hashes={}
    for signal,width in [('EPS1',6000),('FS1',600),('TS1',60)]:
        with z.open(signal+'.txt') as f:
            h=hashlib.sha256()
            means=[]
            for i,line in enumerate(f):
                h.update(line)
                a=np.fromstring(line.decode('ascii'),sep='\t')
                assert len(a)==width and np.isfinite(a).all()
                means.append(float(a.mean()))
        assert len(means)==2205
        outputs[signal]=means; hashes[signal]=h.hexdigest()
    hashes['profile']=hashlib.sha256(z.read('profile.txt')).hexdigest()
with (P/'sources'/'cycle_features.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['cycle_id','cooler','valve','pump_leakage','accumulator_bar','stable_flag','motor_wh','flow_liters','temp_c'])
    for i in picks:w.writerow([i+1,*map(int,profile[i]),format(outputs['EPS1'][i]/60,'.10f'),format(outputs['FS1'][i],'.10f'),format(outputs['TS1'][i],'.10f')])
summary={'source_archive_sha256':ARCHIVE_SHA,'source_member_sha256':hashes,'total_cycles':len(profile),'stable_cycles':int((profile[:,4]==0).sum()),'selected_balanced_cycles':len(picks),'matched_strata':len(groups)//3,'raw_measurements_in_selected_cycles':len(picks)*(6000+600+60),'derived_feature_csv_sha256':hashlib.sha256((P/'sources'/'cycle_features.csv').read_bytes()).hexdigest()}
(P/'source_manifest.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
