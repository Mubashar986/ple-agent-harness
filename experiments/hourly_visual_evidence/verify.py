"""Independent pandas grouping, XML coordinate/label checks, exact ZIP members."""
import gzip,zipfile,sys,io,json,hashlib
from pathlib import Path
from xml.etree import ElementTree as ET
from decimal import Decimal
import pandas as pd
source,root=map(Path,sys.argv[1:3])
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(source.read_bytes())=="b99aeabcbd6cc86f642da3a79d90883425798f58abd3b3302da2fa19dda73768"
with zipfile.ZipFile(source) as z:raw=gzip.decompress(z.read("Metro_Interstate_Traffic_Volume.csv.gz"))
d=pd.read_csv(io.BytesIO(raw),dtype={"date_time":"string","traffic_volume":"int64"})
assert len(d)==48204
projection=(root/"traffic-source.csv").read_bytes()
p=pd.read_csv(io.BytesIO(projection),dtype={"date_time":"string","traffic_volume":"int64"})
assert p.equals(d[["date_time","traffic_volume"]])
g=d.groupby("date_time",sort=True).traffic_volume.agg(n="size",v="first",distinct="nunique")
g["hour"]=pd.to_datetime(g.index).hour
d["hour"]=pd.to_datetime(d.date_time).dt.hour
a=g[g.distinct==1];c=g[g.distinct!=1];m=g[g.n>1]
rows=pd.read_csv(root/"traffic-hour-profile.csv",dtype=str,keep_default_na=False)
assert list(rows.hour)==[str(x) for x in range(24)]
checks=0;reference=[]
for hour in range(24):
    x=a[a.hour==hour].v;y=d[d.hour==hour].traffic_volume
    row={"hour":str(hour),"source_rows":str(len(y)),"agreed_labels":str(len(x)),
         "conflict_labels":str(sum(c.hour==hour)),"multirow_labels":str(sum(m.hour==hour)),
         "agreed_sum":str(x.sum()),"naive_sum":str(y.sum()),
         "agreed_mean":f"{x.mean():.6f}" if len(x) else "",
         "naive_mean":f"{y.mean():.6f}" if len(y) else ""}
    # Decimal exact rounding differs from binary only at floating ties; this archive is checked exactly.
    assert rows.iloc[hour].to_dict()==row,(hour,rows.iloc[hour].to_dict(),row)
    checks+=len(row);reference.append(row)
audit=json.loads((root/"traffic-audit.json").read_text())
expect={"source_url":"https://doi.org/10.24432/C5X60B","source_sha256":sha(projection),"source_rows":len(d),
        "unique_timestamp_labels":len(g),"extra_rows_over_unique_labels":len(d)-len(g),"agreed_labels":len(a),
        "conflict_labels":len(c),"multirow_labels":len(m),"first_label":str(g.index.min()),"last_label":str(g.index.max()),
        "reported_rows_count_sum":int(d.traffic_volume.sum()),"agreed_count_sum":int(a.v.sum())}
assert all(audit[k]==v for k,v in expect.items())
assert "no imputation" in audit["method"].lower()
chart=(root/"traffic-hour-chart.svg").read_bytes()
assert b"<!DOCTYPE" not in chart and b"<!ENTITY" not in chart
rootxml=ET.fromstring(chart);ns="{http://www.w3.org/2000/svg}"
assert rootxml.tag==ns+"svg" and rootxml.attrib["viewBox"]=="0 0 1200 680"
allowed={ns+s for s in ["svg","rect","line","circle","text","polyline"]}
assert all(e.tag in allowed and not any("href" in k or k.startswith("on") for k in e.attrib) for e in rootxml.iter())
els={e.attrib["id"]:e for e in rootxml if "id" in e.attrib}
assert len(els)==49
txt=[e.text for e in rootxml if e.tag==ns+"text"]
assert all(f"{h:02}" in txt for h in range(24))
assert any(sha(projection) in t for t in txt) and any("https://doi.org/10.24432/C5X60B" in t for t in txt)
assert any("No forecasting" in t for t in txt)
scale=int(rootxml.attrib["data-ymax"]);largest=max(float(r[k]) for r in reference for k in ("agreed_mean","naive_mean"))
assert scale>=largest and scale-largest<1000
close=lambda a,b:abs(float(a)-float(b))<=0.000002
points=els["naive-line"].attrib["points"].split()
assert len(points)==24
coords=0
for h,r in enumerate(reference):
    bar=els[f"bar-{h:02}"].attrib;point=els[f"point-{h:02}"].attrib
    ay=550-float(r["agreed_mean"])*380/scale;ny=550-float(r["naive_mean"])*380/scale;cx=107+44*h
    assert bar["data-hour"]==str(h) and bar["data-mean"]==r["agreed_mean"]
    assert point["data-hour"]==str(h) and point["data-mean"]==r["naive_mean"]
    assert close(bar["x"],cx-13) and close(bar["y"],ay) and close(bar["height"],550-ay) and close(point["cx"],cx) and close(point["cy"],ny)
    px,py=points[h].split(",");assert close(px,cx) and close(py,ny);coords+=7
archive=(root/"traffic-results.zip").read_bytes();names=["traffic-audit.json","traffic-hour-chart.svg","traffic-hour-profile.csv"]
with zipfile.ZipFile(io.BytesIO(archive)) as z:
    assert z.namelist()==names and z.testzip() is None
    assert all(z.read(n)==(root/n).read_bytes() for n in names)
print(json.dumps({"source_rows":len(p),"source_cells_verified":len(p)*2,"profile_cells_verified":checks,"audit_fields_verified":len(expect),
    "svg_coordinates_verified":coords,"svg_data_marks_verified":48,"svg_hour_labels_verified":24,"archive_members_verified":3,
    "summary":expect,"chart_scale":scale,"source_raw_sha256":sha(raw)},indent=2,sort_keys=True))
