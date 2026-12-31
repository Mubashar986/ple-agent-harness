"""Independent pandas implementation of audit; checks only real source and actual artifact."""
import csv, hashlib, io, json, math, sys, zipfile
from pathlib import Path
import pandas as pd
archive,root=Path(sys.argv[1]),Path(sys.argv[2])
with zipfile.ZipFile(archive) as z:raw=z.read("AirQualityUCI.csv")
df=pd.read_csv(io.BytesIO(raw),sep=";",decimal=",",dtype={"Date":str,"Time":str})
blank=int(df.isna().all(axis=1).sum())
df=df.dropna(how="all")
fields=[x for x in df.columns[2:] if not x.startswith("Unnamed:")]
dt=pd.to_datetime(df.Date+" "+df.Time,format="%d/%m/%Y %H.%M.%S")
df["month"]=dt.dt.strftime("%Y-%m")
check=0
def eq(a,b):
    global check
    assert a==b,(a,b)
    check+=1
def num(a,b):
    global check
    if pd.isna(b):assert a=="",(a,b)
    else:assert math.isclose(float(a),float(b),abs_tol=5.1e-9,rel_tol=0),(a,b)
    check+=1
report=json.loads((root/"air-audit.json").read_text())
c=(root/"air-monthly.csv").read_bytes()
out=list(csv.DictReader(io.StringIO(c.decode())))
def sha(x):return hashlib.sha256(x).hexdigest()
eq(report["source_url"],"https://doi.org/10.24432/C59K5F")
eq(report["source_sha256"],sha(raw));eq(report["monthly_csv_sha256"],sha(c))
eq(report["record_rows"],len(df));eq(report["blank_rows"],blank)
eq(report["distinct_timestamp_labels"],dt.nunique());eq(report["duplicate_timestamp_rows"],int(dt.duplicated().sum()))
eq(report["first_timestamp_label"],dt.min().isoformat());eq(report["last_timestamp_label"],dt.max().isoformat())
eq(report["months"],df.month.nunique());eq(report["metrics"],len(fields))
eq(report["group_rows"],df.month.nunique()*len(fields));eq(len(out),report["group_rows"])
lookup={(r["month"],r["metric"]):r for r in out};eq(len(lookup),len(out))
for month,group in df.groupby("month"):
    for field in fields:
        a=lookup[month,field];v=group[field];good=v[v.notna() & v.ne(-200)]
        for k,n in [("recorded",len(v)),("valid",len(good)),("sentinel",int(v.eq(-200).sum())),("blank",int(v.isna().sum()))]:eq(int(a[k]),n)
        for k,n in [("mean",good.mean()),("min",good.min()),("max",good.max())]:num(a[k],n)
for f in fields:
    v=df[f]
    eq(report["totals"][f],{"valid":int((v.notna() & v.ne(-200)).sum()),"sentinel":int(v.eq(-200).sum()),"blank":int(v.isna().sum())})
if "--require-zip" in sys.argv:
    with zipfile.ZipFile(root/"air-results.zip") as z:
        eq(z.namelist(),["air-audit.json","air-monthly.csv"]);eq(z.testzip(),None)
        for f in z.namelist():eq(z.read(f),(root/f).read_bytes())
print(json.dumps({"checks":check,"record_rows":len(df),"blank_rows":blank,"metrics":len(fields),"groups":len(out),"sentinel_cells":sum(int(df[f].eq(-200).sum()) for f in fields),"complete":True}))
