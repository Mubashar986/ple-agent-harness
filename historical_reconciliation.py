"""Bounded historical additive-count reconciliation between hourly and daily CSV sources."""
import csv,io,hashlib,json,datetime,collections,re
def reconcile(hour_raw,day_raw,source_url):
    if max(len(hour_raw),len(day_raw))>2_000_000 or not re.fullmatch(r"https://[A-Za-z0-9./_?&=%+-]{1,180}",source_url):raise ValueError("invalid source")
    def rows(raw,extra):
        r=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        fields=r.fieldnames or []
        if len(set(fields))!=len(fields) or not set(["dteday","workingday","casual","registered","cnt",*extra])<=set(fields):raise ValueError("missing or duplicate headers")
        for i,x in enumerate(r):
            if i>=50000 or None in x or any(v is None for v in x.values()):raise ValueError("invalid or oversized rows")
            try:
                date=datetime.date.fromisoformat(x["dteday"]);work=int(x["workingday"]);c,n,t=(int(x[k]) for k in ("casual","registered","cnt"))
                h=int(x["hr"]) if extra else None
            except (ValueError,KeyError,TypeError,OverflowError) as exc:raise ValueError("invalid observation") from exc
            if work not in (0,1) or min(c,n,t)<0 or max(c,n,t)>10**9 or c+n!=t or (h is not None and not 0<=h<24):raise ValueError("invalid count or hour identity")
            yield date,work,c,n,t,h
    daily={}
    for date,w,c,n,t,_ in rows(day_raw,[]):
        if date in daily:raise ValueError("duplicate daily date")
        daily[date]=(w,c,n,t)
    if not daily:raise ValueError("missing daily rows")
    if (max(daily)-min(daily)).days+1!=len(daily):raise ValueError("daily calendar incomplete")
    hours=set(); hs=collections.defaultdict(lambda:[0,0,0,0])
    for date,w,c,n,t,h in rows(hour_raw,["hr"]):
        if (date,h) in hours or date not in daily or w!=daily[date][0]:raise ValueError("duplicate or unmatched hour")
        hours.add((date,h));v=hs[date];v[0]+=1;v[1]+=c;v[2]+=n;v[3]+=t
    if set(hs)!=set(daily) or any(tuple(hs[d][1:])!=daily[d][1:] for d in daily):raise ValueError("daily reconciliation mismatch; no outputs")
    buckets=collections.defaultdict(lambda:[0,0,0,0,0])
    for d,(w,c,n,t) in daily.items():
        v=buckets[(d.strftime("%Y-%m"),w)];v[0]+=1;v[1]+=hs[d][0];v[2]+=c;v[3]+=n;v[4]+=t
    buff=io.StringIO();writer=csv.writer(buff,lineterminator="\n")
    writer.writerow(["month","workingday","days","observed_hours","absent_hour_slots","casual","registered","rentals","rentals_per_observed_hour"])
    for (m,w),(days,n,c,r,t) in sorted(buckets.items()):
        writer.writerow([m,w,days,n,days*24-n,c,r,t,f"{t/n:.6f}"])
    counts=[sum(x[k] for x in daily.values()) for k in (1,2,3)]
    state={"source_url":source_url,"hour_sha256":hashlib.sha256(hour_raw).hexdigest(),"day_sha256":hashlib.sha256(day_raw).hexdigest(),"date_start":min(daily).isoformat(),"date_end":max(daily).isoformat(),"days":len(daily),"observed_hours":len(hours),"calendar_hour_slots":24*len(daily),"absent_hour_slots":24*len(daily)-len(hours),"daily_counts_reconciled":len(daily),"monthly_groups":len(buckets),"casual":counts[0],"registered":counts[1],"rentals":counts[2],"scope":"Historical counts only; absent hour slots are not independently classified as zero or missing."}
    return buff.getvalue().encode(),(json.dumps(state,sort_keys=True,indent=2)+"\n").encode(),state
