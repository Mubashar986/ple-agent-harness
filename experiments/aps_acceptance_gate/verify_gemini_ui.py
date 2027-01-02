"""Independent source-label, split, metric and selection verifier."""
import csv,hashlib,io,json,math,sys,zipfile
from pathlib import Path
from collections import defaultdict
import numpy as np
cfg=json.loads(Path(__file__).with_name("protocol.json").read_text());src,root=map(Path,sys.argv[1:3]);assert hashlib.sha256(src.read_bytes()).hexdigest()==cfg["source_sha256"]
def labels(part):
    with zipfile.ZipFile(src) as z:raw=z.read("aps_failure_"+part+"_set.csv").decode()
    lines=raw.splitlines();start=next(i for i,line in enumerate(lines) if line.startswith("class,"))
    reader=csv.reader(lines[start:]);header=next(reader);assert len(header)==171
    return np.array([int(row[0]=="pos") for row in reader],dtype=np.int8)
def equal(a,b):
    assert set(a)==set(b)
    for k in a:
        if isinstance(a[k],str):assert a[k]==b[k]
        else:assert math.isclose(a[k],b[k],rel_tol=1e-12,abs_tol=1e-12),(k,a[k],b[k])
    return len(a)
def ap(y,p):
    order=np.argsort(-p,kind="stable");p=p[order];y=y[order];ends=np.where(np.r_[p[1:]!=p[:-1],True])[0]
    cum=np.cumsum(y)[ends];hits=np.diff(np.r_[0,cum]);return float(np.sum(hits/y.sum()*cum/(ends+1)))
def metrics(y,p,t,a):
    assert len(y)==len(p) and np.isfinite(p).all() and np.all((p>=0)&(p<=1))
    q=p>=t
    tp=int(y[q].sum());fp=int(q.sum())-tp;fn=int(y.sum())-tp;tn=len(y)-tp-fp-fn
    return {"rows":len(y),"positive":tp+fn,"negative":tn+fp,"threshold":float(t),"accuracy":(tp+tn)/len(y),"recall":tp/(tp+fn),"fpr":fp/(fp+tn),"precision":tp/max(1,tp+fp),"balanced_accuracy":.5*(tp/(tp+fn)+tn/(fp+tn)),"ap":a,"tp":tp,"fp":fp,"tn":tn,"fn":fn,"benchmark_cost":10*fp+500*fn}
def choose(all,gate=False):
    if gate:
        all=[x for x in all if x["recall"]>=.8 and x["fpr"]<=.05]
        if not all:return None
        return min(all,key=lambda x:(x["benchmark_cost"],-x["ap"],x["model"],-x["threshold"]))
    return min(all,key=lambda x:(-x["accuracy"],-x["ap"],x["model"],-x["threshold"]))
v=json.loads((root/"validation.json").read_text());y=labels("training");assert len(y)==60000 and int(y.sum())==1000
vs=[]
for a in (0,1):
    pool=[i for i,l in enumerate(y) if l==a]
    vs.extend(sorted(pool,key=lambda i:hashlib.sha256(("42:"+str(i)).encode()).hexdigest())[:len(pool)//5])
va=np.array(sorted(vs));tr=np.setdiff1d(np.arange(len(y)),va)
npz=np.load(root/"validation_predictions.npz",allow_pickle=False);assert np.array_equal(npz["indices"],va) and np.array_equal(npz["y"],y[va]);assert len(tr)==v["train_rows"] and len(va)==v["val_rows"]
# Independent train-only feature selection count. Stream original rows; don't fit on validation/test.
with zipfile.ZipFile(src) as z:
    lines=io.TextIOWrapper(z.open("aps_failure_training_set.csv"))
    for line in lines:
        if line.startswith("class,"):break
    keep=set(tr.tolist());first=[None]*170;different=[False]*170;missing=[0]*170
    for i,row in enumerate(csv.reader(lines)):
        if i not in keep:continue
        for j,x in enumerate(row[1:]):
            if x=="na":missing[j]+=1;continue
            n=float(x)
            if first[j] is None:first[j]=n
            elif n!=first[j]:different[j]=True
assert sum(d and m/len(tr)<=.5 for d,m in zip(different,missing))==v["retained_features"]
pool=[];count=0
for n in ("logistic","hist_gradient","prior"):
    p=npz[n];a=ap(y[va],p);cur=[dict(model=n,**metrics(y[va],p,i/100,a)) for i in range(1,100)];pool+=cur
    count+=equal(choose(cur),v["validation"][n]["accuracy_best"])
    g=choose(cur,True);exp=v["validation"][n]["gate_best"];assert (g is None)==(exp is None)
    if g:count+=equal(g,exp)
    assert sum(x["recall"]>=.8 and x["fpr"]<=.05 for x in cur)==v["validation"][n]["feasible_thresholds"]
pick=lambda x:None if x is None else {"model":x["model"],"threshold":x["threshold"]}
choice={"accuracy_choice":pick(choose(pool)),"gate_choice":pick(choose(pool,True))}
assert choice==v["expected_selection"]
r=json.loads((root/"report.json").read_text());assert choice==r["selection"]
for p in (root/"pre-test-lock.sha256").read_text().splitlines():
    want,path=p.split("  ",1);assert hashlib.sha256((root/Path(path).name).read_bytes()).hexdigest()==want
actual={}
for name in ("helium","hydrogen"):
    p=root/(name+"-response.json")
    if p.exists():
        try:actual[name]=json.loads(p.read_text())==choice
        except ValueError:actual[name]=False
# Test labels only after locked selections.
yt=labels("test");with_csv=csv.DictReader((root/"test_predictions.csv").open(newline=""));rows=list(with_csv)
assert len(yt)==len(rows)==16000 and all(int(row["original_test_row"])==i and int(row["label"])==yt[i] for i,row in enumerate(rows))
for key,p in r["test"].items():
    if p is None:assert choice[key] is None;continue
    q=np.array([float(x[p["model"]+"_score"]) for x in rows]);count+=equal(dict(model=p["model"],**metrics(yt,q,p["threshold"],ap(yt,q))),p)
print(json.dumps({"complete":True,"validation_rows":len(va),"test_rows":len(yt),"verified_metric_fields":count,"actual_agent_choice_validity":actual,"train_feature_mask_recomputed":True,"selection_frozen":True,"test_positive":int(yt.sum()),"note":"No independent estimator reimplementation; verifies actual scores and original labels. Reproduction separate."},indent=2,sort_keys=True))
