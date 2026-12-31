"""Bounded descriptive historical regression with complete predictor-group holdout."""
from __future__ import annotations
import csv,io,hashlib,json,math,re
from decimal import Decimal,InvalidOperation
import numpy as np

METHODS=("mean","linear_age","linear_log_age","quadratic_log_age")
def canonical(value):
    d=Decimal(value)
    if not d.is_finite() or not 0<d<=1000000:
        raise ValueError("age must be positive and bounded")
    return format(d.normalize(),"f")
def split(a):
    k=int(hashlib.sha256(canonical(a).encode()).hexdigest(),16)%10
    return "train" if k<6 else "validation" if k<8 else "test"
def design(a,method):
    if method=="mean": return np.empty((len(a),0))
    if method=="linear_age": return a[:,None]
    q=np.log(a)
    if method=="linear_log_age": return q[:,None]
    if method=="quadratic_log_age": return np.column_stack([q,q*q])
    raise ValueError("unknown method")
def predict(a,y,b,m):
    A,B=design(a,m),design(b,m)
    if A.shape[1]:
        mu=A.mean(axis=0); sd=A.std(axis=0)
        if np.any(sd==0):raise ValueError("degenerate training features")
        A=(A-mu)/sd;B=(B-mu)/sd
    A=np.column_stack([np.ones(len(a)),A]);B=np.column_stack([np.ones(len(b)),B])
    beta=np.linalg.lstsq(A,y,rcond=None)[0];return B@beta
def metric(y,p):
    e=np.asarray(y)-np.asarray(p)
    return {"mae_mpa":round(float(np.mean(np.abs(e))),9),"rmse_mpa":round(float(np.sqrt(np.mean(e*e))),9)}
def run_historical_regression(raw,source_url):
    if len(raw)>1_000_000 or not re.fullmatch(r"https://[A-Za-z0-9./_?&=%+-]{1,180}",source_url):
        raise ValueError("invalid historical source")
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if reader.fieldnames!=["age_days","strength_mpa"]:raise ValueError("expected exact historical age/strength columns")
    xs=[];ys=[];labels=[]
    for r in reader:
        if len(xs)>=50000 or None in r or any(v is None for v in r.values()):raise ValueError("malformed or oversized CSV")
        try:
            age=canonical(r["age_days"]);y=float(r["strength_mpa"])
        except (InvalidOperation,ValueError,TypeError,OverflowError) as e:raise ValueError("invalid measurement") from e
        if not math.isfinite(y) or abs(y)>1e6:raise ValueError("nonfinite or out-of-bounds measurement")
        xs.append(float(age));ys.append(y);labels.append(split(age))
    A=np.array(xs);Y=np.array(ys);L=np.array(labels)
    masks={s:L==s for s in ("train","validation","test")}
    groups={s:len(set(A[mask])) for s,mask in masks.items()}
    if min(groups.values())<2:raise ValueError("insufficient distinct age groups")
    tr,va,te=(masks[s] for s in ("train","validation","test"))
    v={m:metric(Y[va],predict(A[tr],Y[tr],A[va],m)) for m in METHODS}
    chosen=min(METHODS,key=lambda m:(v[m]["rmse_mpa"],m))
    dev=tr|va
    p=predict(A[dev],Y[dev],A[te],chosen);b=predict(A[dev],Y[dev],A[te],"mean")
    summary={"source_url":source_url,"source_sha256":hashlib.sha256(raw).hexdigest(),"rows":len(A),
        "split_rows":{s:int(mask.sum()) for s,mask in masks.items()},"split_age_groups":groups,
        "validation":v,"chosen":chosen,"selected_test":metric(Y[te],p),"mean_test":metric(Y[te],b),
        "scope":"Historical age-only regression; no concrete design, causal claim or certification."}
    f=io.StringIO();w=csv.writer(f,lineterminator="\n");w.writerow(["source_row","age_days","selected_prediction_mpa","mean_prediction_mpa"])
    for i,a,x,z in zip(np.flatnonzero(te)+1,A[te],p,b):w.writerow([int(i),format(a,".12g"),format(x,".12g"),format(z,".12g")])
    return f.getvalue().encode(),(json.dumps(summary,sort_keys=True,indent=2)+"\n").encode(),summary
