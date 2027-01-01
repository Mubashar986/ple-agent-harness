"""Read-only, bounded historical measurement join. Explicit model plan; no plan repair."""
import csv, hashlib, io, json, math
from collections import Counter

def _rows(raw, fields, limit=1500):
    if len(raw)>100000:raise ValueError("source byte limit exceeded")
    r=csv.DictReader(io.StringIO(raw.decode("utf-8")))
    if r.fieldnames!=fields:raise ValueError("source column contract mismatch")
    out=[]
    for x in r:
        if len(out)>=limit or None in x or any(v is None for v in x.values()):raise ValueError("source row limit or malformed row")
        out.append(x)
    return out

def build(left,right,metadata,join,keys,metadata_join,source_url,required_union=False):
    if join not in ("inner","left","right","full") or keys!=["country_id","year"] or metadata_join not in ("inner","left"):
        raise ValueError("unsupported plan: unique compound keys required")
    meta={}
    for x in _rows(metadata,["country_id","region"]):
        k=x["country_id"]
        if not k or k in meta or not x["region"]:raise ValueError("invalid metadata")
        meta[k]=x["region"]
    def measure(raw):
        out={}
        for x in _rows(raw,["country_id","year","value"]):
            k=(x["country_id"],int(x["year"]));v=x["value"]
            if k in out or not k[0] or not math.isfinite(float(v)):raise ValueError("invalid measurement")
            out[k]=v
        return out
    l,r=measure(left),measure(right)
    sets={"full":l.keys()|r.keys(),"left":set(l),"right":set(r),"inner":l.keys()&r.keys()}
    keys_out=sets[join]
    # Model chooses the relation; the authorized contract independently checks
    # exact keys after metadata filtering, without substituting its own plan.
    actual_keys={k for k in keys_out if metadata_join=="left" or k[0] in meta}
    if required_union and actual_keys!=l.keys()|r.keys():
        missing=(l.keys()|r.keys())-actual_keys
        raise ValueError(f"key coverage contract failed: selected plan yields {len(actual_keys)} keys; actual union {len(l.keys()|r.keys())}; missing {len(missing)} keys ({len(missing & (l.keys()-r.keys()))} left-only, {len(missing & (r.keys()-l.keys()))} right-only). Choose a plan retaining all observed keys")
    if len(keys_out)>1500:raise ValueError("output row limit exceeded")
    buf=io.StringIO(newline="");w=csv.writer(buf)
    w.writerow(["country_id","year","region","left_value","right_value","status"])
    counts=Counter()
    for k in sorted(keys_out):
        if metadata_join=="inner" and k[0] not in meta:continue
        status="both" if k in l and k in r else "left_only" if k in l else "right_only"
        w.writerow([*k,meta.get(k[0],""),l.get(k,""),r.get(k,""),status]);counts[status]+=1
    result=buf.getvalue().encode()
    audit={"source_url":source_url,"plan":{"join":join,"keys":keys,"metadata_join":metadata_join},
           "source_rows":{"left":len(l),"right":len(r),"metadata":len(meta)},
           "actual_union":len(l.keys()|r.keys()),"actual_intersection":len(l.keys()&r.keys()),
           "output_rows":sum(counts.values()),"status_counts":dict(counts),
           "source_sha256":{k:hashlib.sha256(v).hexdigest() for k,v in (("left",left),("right",right),("metadata",metadata))},
           "csv_sha256":hashlib.sha256(result).hexdigest()}
    return result,(json.dumps(audit,sort_keys=True,indent=2)+"\n").encode(),audit
