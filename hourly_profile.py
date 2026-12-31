"""Historical descriptive count profiles from exact source timestamp labels."""
import csv,io,json,re,hashlib
from collections import defaultdict
from datetime import datetime
from decimal import Decimal,localcontext,ROUND_CEILING
from xml.etree import ElementTree as ET

NS="http://www.w3.org/2000/svg"
ET.register_namespace("",NS)

def fmt(x):
    return str(Decimal(x).quantize(Decimal("0.000001")))

def render_svg(rows,source_hash,source_url):
    """Static vector only: no executable content or external hrefs."""
    root=ET.Element("{"+NS+"}svg",width="1200",height="680",viewBox="0 0 1200 680",role="img")
    def el(tag,attrs=None,text=None):
        e=ET.SubElement(root,"{"+NS+"}"+tag,{k:str(v) for k,v in (attrs or {}).items()})
        if text is not None:e.text=text
        return e
    def tx(x,y,t,size=15,fill="#19334d",**attrs):
        return el("text",{"x":x,"y":y,"font-family":"DejaVu Sans, sans-serif","font-size":size,"fill":fill,**attrs},t)
    el("rect",{"width":1200,"height":680,"fill":"#f8fafc"})
    tx(45,48,"Historical hourly count profile",30,**{"font-weight":"bold"})
    tx(45,77,"Agreed timestamp labels counted once; row-weighted mean shown for comparison",16)
    tx(45,102,"Recorded source labels only | No forecasting, navigation or operational advice",14)
    el("rect",{"x":70,"y":122,"width":15,"height":15,"fill":"#147d91"})
    tx(93,135,"Unique agreed label mean",15)
    el("line",{"x1":365,"x2":392,"y1":130,"y2":130,"stroke":"#bc641d","stroke-width":3})
    tx(400,135,"Naive source-row mean",15)
    left=85;baseline=550;top=170;step=44;width=27
    values=[Decimal(r[k]) for r in rows for k in ("agreed_mean","naive_mean") if r[k]!=""]
    upper=max(1000,int((max(values,default=Decimal(0))/1000).to_integral_value(rounding=ROUND_CEILING))*1000)
    root.set("data-ymax",str(upper))
    def y(v):return Decimal(baseline)-Decimal(v)*(baseline-top)/upper
    for i in range(6):
        tick=Decimal(upper)*i/5; yy=fmt(y(tick))
        el("line",{"x1":left,"y1":yy,"x2":left+24*step,"y2":yy,"stroke":"#d8e0ea","stroke-width":1})
        tx(75,Decimal(yy)+5,str(int(tick)),13,**{"text-anchor":"end"})
    tx(85,161,"Mean reported count / observed label",14)
    line=[]
    for r in rows:
        h=r["hour"];cx=left+step*h+step//2
        if r["agreed_mean"]!="":
            yv=y(r["agreed_mean"])
            el("rect",{"id":f"bar-{h:02}","x":cx-width//2,"y":fmt(yv),"width":width,"height":fmt(Decimal(baseline)-yv),"fill":"#147d91","data-hour":h,"data-mean":r["agreed_mean"]})
        if r["naive_mean"]!="":
            yn=y(r["naive_mean"]);line.append((cx,yn))
            el("circle",{"id":f"point-{h:02}","cx":cx,"cy":fmt(yn),"r":3.6,"fill":"#bc641d","data-hour":h,"data-mean":r["naive_mean"]})
        tx(cx,574,f"{h:02}",13,**{"text-anchor":"middle"})
    if len(line)==24:
        el("polyline",{"id":"naive-line","points":" ".join(f"{x},{fmt(yy)}" for x,yy in line),"fill":"none","stroke":"#bc641d","stroke-width":2.3})
    tx(612,600,"Hour of source timestamp label (00–23)",15,**{"text-anchor":"middle"})
    tx(45,630,"Source: "+source_url,15)
    tx(45,652,"SHA-256: "+source_hash,12)
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)

def profile_counts(raw,source_url):
    if len(raw)>4_000_000 or not re.fullmatch(r"https://[A-Za-z0-9./_?&=%+-]{1,180}",source_url):raise ValueError("source bounds")
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if reader.fieldnames!=["date_time","traffic_volume"]:raise ValueError("expected exact projected headers")
    grouped=defaultdict(list)
    naive=defaultdict(list)
    n=0
    for r in reader:
        n+=1
        if n>100_000 or None in r or any(x is None for x in r.values()):raise ValueError("row bounds")
        s=r["date_time"];v=r["traffic_volume"]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:00:00",s) or not re.fullmatch(r"\d{1,9}",v):raise ValueError("invalid hourly label or count")
        dt=datetime.strptime(s,"%Y-%m-%d %H:%M:%S")
        val=int(v);grouped[s].append(val);naive[dt.hour].append(val)
    if not grouped:raise ValueError("empty count data")
    agreed=defaultdict(list);conflicts=defaultdict(int);multi=defaultdict(int)
    for label,vals in grouped.items():
        h=int(label[11:13])
        if len(vals)>1:multi[h]+=1
        if len(set(vals))==1:agreed[h].append(vals[0])
        else:conflicts[h]+=1
    rows=[]
    with localcontext() as c:
        c.prec=40
        for h in range(24):
            a,b=agreed[h],naive[h]
            rows.append({"hour":h,"source_rows":len(b),"agreed_labels":len(a),"conflict_labels":conflicts[h],"multirow_labels":multi[h],"agreed_sum":sum(a),"naive_sum":sum(b),
                         "agreed_mean":fmt(Decimal(sum(a))/len(a)) if a else "",
                         "naive_mean":fmt(Decimal(sum(b))/len(b)) if b else ""})
    sha=hashlib.sha256(raw).hexdigest()
    summary={"source_url":source_url,"source_sha256":sha,"source_rows":n,"unique_timestamp_labels":len(grouped),
             "extra_rows_over_unique_labels":n-len(grouped),"agreed_labels":sum(r["agreed_labels"] for r in rows),
             "conflict_labels":sum(conflicts.values()),"multirow_labels":sum(multi.values()),
             "first_label":min(grouped),"last_label":max(grouped),
             "reported_rows_count_sum":sum(r["naive_sum"] for r in rows),
             "agreed_count_sum":sum(r["agreed_sum"] for r in rows),
             "method":"Exact timestamp label; collapse identical counts, exclude conflicts; no imputation, no removal of zeros; historical description only."}
    out=io.StringIO(newline="");w=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n");w.writeheader();w.writerows(rows)
    csv_bytes=out.getvalue().encode();svg=render_svg(rows,sha,source_url)
    audit=(json.dumps(summary,sort_keys=True,indent=2)+"\n").encode()
    return csv_bytes,svg,audit,summary
