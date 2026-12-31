"""Independent stdlib verifier, never supplied to the model."""
import argparse, calendar, csv, datetime as dt, io, json, math, zipfile
from decimal import Decimal
from collections import defaultdict, Counter
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--verification',type=Path,required=True);a=p.parse_args()
counts=Counter();monthly=defaultdict(list);annual=defaultdict(list);seen=set();stations=set()
with zipfile.ZipFile(a.source) as z:
    for n in sorted(z.namelist()):
        if not n.endswith('.csv'):continue
        labels=set()
        with z.open(n) as f:
            for r in csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig')):
                counts['source_rows']+=1
                s=r['station'];labels.add(s);stations.add(s)
                try:t=dt.datetime(*(int(r[k]) for k in ['year','month','day','hour']))
                except ValueError:counts['invalid_timestamp_count']+=1;continue
                if (s,t) in seen:counts['duplicate_timestamp_count']+=1
                seen.add((s,t))
                if t.year!=2016:continue
                counts['year_rows']+=1
                v=None if r['PM2.5']=='NA' else Decimal(r['PM2.5'])
                assert v is None or v.is_finite()
                monthly[(s,t.month)].append(v);annual[s].append(v)
        assert len(labels)==1 and f"PRSA_Data_{next(iter(labels))}_20130301-20170228.csv"==Path(n).name
assert len(stations)==12 and counts['invalid_timestamp_count']==counts['duplicate_timestamp_count']==0
def vals(vs,h):
    valid=[v for v in vs if v is not None]
    return [h,len(vs),len(valid),len(vs)-len(valid),None if not valid else sum(valid)/len(valid)]
mexp=[([s,f'2016-{m:02d}'],vals(monthly[(s,m)],calendar.monthrange(2016,m)[1]*24)) for s in sorted(stations) for m in range(1,13)]
aexp=[([s],vals(annual[s],8784)) for s in sorted(stations)]
checks=[]; errors=[]
def check(label,okay):
    checks.append(bool(okay))
    if not okay: errors.append(label)
for filename,keys,expected in [('monthly.csv',['station','month'],mexp),('annual.csv',['station'],aexp)]:
    metrics=['expected_hours','observed_hours','valid_pm25','missing_pm25','mean_pm25_ug_m3']
    with (a.out/filename).open() as f:
        reader=csv.DictReader(f);rows=list(reader)
    check(filename+' columns',reader.fieldnames==keys+metrics);check(filename+' count',len(rows)==len(expected))
    for i,(idvals,v) in enumerate(expected):
        if i>=len(rows):check(f'{filename} missing row {i}',False);continue
        row=rows[i]
        for k,expect in zip(keys,idvals):check(f'{filename}:{i}:{k}',row.get(k)==expect)
        for k,expect in zip(metrics,v):
            actual=row.get(k)
            try:ok=(actual=='' if expect is None else abs(Decimal(actual)-expect)<=Decimal('0.000000500001')) if k.startswith('mean_') else int(actual)==expect
            except Exception:ok=False
            check(f'{filename}:{i}:{k}',ok)
max_s=min(aexp,key=lambda v:(-v[1][-1],v[0][0]))[0][0];min_s=min(aexp,key=lambda v:(v[1][-1],v[0][0]))[0][0]
expected_summary={'source_rows':counts['source_rows'],'year_rows':counts['year_rows'],'station_count':12,'invalid_timestamp_count':counts['invalid_timestamp_count'],'duplicate_timestamp_count':counts['duplicate_timestamp_count'],'monthly_rows':144,'annual_rows':12,'pm25_unit':'ug/m^3','highest_observed_mean_station':max_s,'lowest_observed_mean_station':min_s}
s=json.loads((a.out/'summary.json').read_text());check('summary keys',set(s)==set(expected_summary))
for k,v in expected_summary.items():check('summary '+k,s.get(k)==v)
check('exact output files',sorted(x.name for x in a.out.iterdir())==['annual.csv','monthly.csv','summary.json'])
result={'checks_passed':sum(checks),'checks_total':len(checks),'exact_task_pass':all(checks),'errors':errors[:50],'source':expected_summary,'annual_valid_pm25':sum(v[1][2] for v in aexp),'annual_missing_pm25':sum(v[1][3] for v in aexp)}
a.verification.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2));raise SystemExit(not all(checks))
