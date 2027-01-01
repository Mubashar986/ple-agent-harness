"""Independent raw source and metric verifier; no sklearn metrics or experiment import."""
import csv,json,hashlib,math,re,sys,zipfile
from collections import Counter,defaultdict
from datetime import datetime
from pathlib import Path
import numpy as np
def read(p):return json.loads(p.read_text())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def metrics(y,p,t):
    assert len(y)==len(p) and all(v in (0,1) for v in y) and all(math.isfinite(x) and 0<=x<=1 for x in p)
    P=sum(y);N=len(y)-P;assert P and N
    tp=sum(v==1 and x>=t for v,x in zip(y,p));tn=sum(v==0 and x<t for v,x in zip(y,p));fp=N-tn;fn=P-tp
    # AP is non-interpolated precision weighted by recall increments, tied scores grouped.
    g=defaultdict(list)
    for v,x in zip(y,p):g[x].append(v)
    count=found=0;ap=0.
    for score,group in sorted(g.items(),reverse=True):
        count+=len(group);hits=sum(group);found+=hits;ap+=(hits/P)*(found/count)
    return {"rows":len(y),"fail":P,"pass":N,"threshold":t,"average_precision":ap,"balanced_accuracy":.5*(tp/P+tn/N),"accuracy":(tp+tn)/len(y),"precision":tp/max(1,tp+fp),"recall":tp/P,"false_positive_rate":fp/N,"tn":tn,"fp":fp,"fn":fn,"tp":tp}
def compare(a,b):
    assert set(a)==set(b)
    for k in a:assert math.isclose(a[k],b[k],rel_tol=1e-12,abs_tol=1e-12),(k,a[k],b[k])
    return len(a)
src,root=Path(sys.argv[1]),Path(sys.argv[2]);cfg=read(Path(__file__).with_name("protocol.json"));assert digest(src)==cfg["source_sha256"]
with zipfile.ZipFile(src) as z:
    labels=[]
    for i,line in enumerate(z.read("secom_labels.data").decode().splitlines()):
        m=re.fullmatch(r'(-?1) "([^"]+)"',line);assert m
        labels.append((datetime.strptime(m[2],"%d/%m/%Y %H:%M:%S"),i,int(m[1]=="1")))
    raw=[x.split() for x in z.read("secom.data").decode().splitlines()]
assert len(raw)==len(labels)==1567 and set(map(len,raw))=={590}
groups=defaultdict(list)
for dt,i,y in sorted(labels):groups[dt.date()].append((dt,i,y))
fold=[[],[],[]];k=0
for day,rows in sorted(groups.items()):
    fold[k].extend(rows)
    if k==0 and len(fold[0])>=.6*len(labels):k=1
    elif k==1 and len(fold[0])+len(fold[1])>=.8*len(labels):k=2
tr,va,te=fold;assert max(x[0].date() for x in tr)<min(x[0].date() for x in va) and max(x[0].date() for x in va)<min(x[0].date() for x in te)
r=read(root/"report.json");p=read(root/"response-01.json");v=read(root/"validation.json");choice=read(root/"response-02.json");review=read(root/"response-03.json")
assert r["selection"]==choice==read(root/"selection.json")==v["expected_selection"]
assert r["fit_count"]==len(p["models"]) and r["profile"]["split_ranges"]==[{"label":n,"first":s[0][0].date().isoformat(),"last":s[-1][0].date().isoformat(),"rows":len(s)} for n,s in zip(("train","validation","test"),fold)]
# Independent training-only feature count via textual records.
kept=0
for col in zip(*(raw[i] for _,i,_ in tr)):
    obs=[float(x) for x in col if x.lower()!="nan"]
    if len(set(obs))>1 and 1-len(obs)/len(tr)<=p["missing_cutoff"]:kept+=1
assert kept==r["retained_features"]==v["retained_features"]
assert [sum(x[2] for x in s) for s in fold]==[r["profile"]["train_fail"],v["validation"]["prior"]["fail"],r["test_selected"]["fail"]]
counts=0;vals=np.load(root/"validation_predictions.npz",allow_pickle=False);y=[x[2] for x in va];assert vals["y"].tolist()==y
prior=sum(x[2] for x in tr)/len(tr)
sc={}
for n in p["models"]:
    q=vals[n].tolist();t=max((i/10 for i in range(1,10)),key=lambda t:(metrics(y,q,t)["balanced_accuracy"],t));sc[n]=metrics(y,q,t);counts+=compare(sc[n],v["validation"][n])
counts+=compare(metrics(y,[prior]*len(y),.5),v["validation"]["prior"])
winner=sorted(p["models"],key=lambda n:(-sc[n]["average_precision"],n))[0]
assert choice=={"model":winner,"threshold":sc[winner]["threshold"]}
with (root/"test_predictions.csv").open(newline="") as f:
    rows=list(csv.DictReader(f))
assert len(rows)==len(te)
test_scores=[];yy=[]
for row,(dt,i,y) in zip(rows,te):
    assert row["timestamp"]==dt.isoformat() and int(row["original_row"])==i and int(row["label"])==y
    q=float(row["score"]);assert int(row["prediction"])==int(q>=choice["threshold"]) and float(row["prior_score"])==prior
    test_scores.append(q);yy.append(y)
counts+=compare(metrics(yy,test_scores,choice["threshold"]),r["test_selected"])
counts+=compare(metrics(yy,[prior]*len(yy),.5),r["test_prior"])
m=r["test_selected"];b=r["test_prior"]
expected={"verdict":"reject_operational_use","missed_failures":m["fn"],"false_alarms":m["fp"],"selected_ap":m["average_precision"],"prior_ap":b["average_precision"],"selected_balanced_accuracy":m["balanced_accuracy"]}
assert set(review)==set(expected)|{"explanation"} and isinstance(review["explanation"],str)
for k,x in expected.items():
    assert review[k]==x,(k,review[k],x)
assert m["recall"]==0 and m["average_precision"]<b["average_precision"]
for line in (root/"pre-test-lock.sha256").read_text().splitlines():
    want,pth=line.split("  ",1);assert digest(root/Path(pth).name)==want
result={"complete":True,"train_days":len({x[0].date() for x in tr}),"validation_days":len({x[0].date() for x in va}),"test_days":len({x[0].date() for x in te}),"train_rows":len(tr),"validation_rows":len(va),"test_rows":len(te),"retained_features":kept,"verified_metric_fields":counts,"verified_test_prediction_rows":len(rows),"verified_verdict_fields":len(expected),"selection_frozen":True,"note":"Does not independently reimplement fitted estimators; checks recorded predictions and independent raw labels/metrics. Replay of estimators handled separately."}
print(json.dumps(result,indent=2,sort_keys=True))
