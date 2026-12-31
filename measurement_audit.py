"""Bounded historical measurement completeness audit, not live air-quality advice."""
import csv, io, json, hashlib
from collections import defaultdict, Counter
from datetime import datetime
from decimal import Decimal, InvalidOperation

def audit_measurements(raw:bytes,source_url:str):
    if len(raw)>8_000_000:raise ValueError("source too large")
    rr=csv.reader(io.StringIO(raw.decode("utf-8-sig")),delimiter=";")
    headers=next(rr); fields=[h for h in headers if h]
    if headers[:len(fields)]!=fields or fields[:2]!=["Date","Time"] or len(set(fields))!=len(fields) or not 1<=len(fields)-2<=40:
        raise ValueError("unexpected source header")
    groups=defaultdict(lambda:[0,0,0,Decimal(0),None,None])
    months=Counter();timestamps=Counter();blank_rows=0;records=0
    for row in rr:
        if not any(row):blank_rows+=1;continue
        if len(row)!=len(headers) or any(row[len(fields):]):raise ValueError("invalid record width")
        stamp=datetime.strptime(row[0]+" "+row[1],"%d/%m/%Y %H.%M.%S")
        month=stamp.strftime("%Y-%m");months[month]+=1;timestamps[stamp]+=1;records+=1
        if records>100_000:raise ValueError("too many records")
        for field,value in zip(fields[2:],row[2:len(fields)]):
            g=groups[month,field]
            if not value.strip():g[2]+=1;continue
            try:v=Decimal(value.replace(",","."))
            except InvalidOperation:raise ValueError("non-numeric measurement")
            if not v.is_finite():raise ValueError("non-finite measurement")
            if v==Decimal(-200):g[1]+=1;continue
            g[0]+=1;g[3]+=v
            g[4]=v if g[4] is None else min(g[4],v)
            g[5]=v if g[5] is None else max(g[5],v)
    if not records:raise ValueError("no data records")
    buf=io.StringIO(newline="");w=csv.writer(buf,lineterminator="\n")
    w.writerow(["month","metric","recorded","valid","sentinel","blank","mean","min","max"])
    totals={}
    def fmt(v):return "" if v is None else str(v.quantize(Decimal("0.00000001")))
    for month in sorted(months):
        for field in fields[2:]:
            valid,sentinel,blank,total,lo,hi=groups[month,field]
            if valid+sentinel+blank!=months[month]:raise ValueError("count invariant")
            w.writerow([month,field,months[month],valid,sentinel,blank,fmt(total/valid if valid else None),fmt(lo),fmt(hi)])
    for field in fields[2:]:
        totals[field]={k:sum(groups[m,field][i] for m in months) for i,k in enumerate(["valid","sentinel","blank"])}
    c=buf.getvalue().encode()
    report={"source_url":source_url,"source_sha256":hashlib.sha256(raw).hexdigest(),"monthly_csv_sha256":hashlib.sha256(c).hexdigest(),"record_rows":records,"blank_rows":blank_rows,"distinct_timestamp_labels":len(timestamps),
            "duplicate_timestamp_rows":records-len(timestamps),"first_timestamp_label":min(timestamps).isoformat(),"last_timestamp_label":max(timestamps).isoformat(),"months":len(months),"metrics":len(fields)-2,"group_rows":len(groups),"totals":totals,"missing_rule":"exact -200 sentinel or empty field; no imputation; repeated timestamp labels retained; timezone not inferred"}
    j=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    summary={k:report[k] for k in ["record_rows","blank_rows","distinct_timestamp_labels","duplicate_timestamp_rows","months","metrics","group_rows"]}
    return c,j,summary
