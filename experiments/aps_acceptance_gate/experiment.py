"""Bounded research-only classification on the original UCI APS dataset."""
import argparse,hashlib,io,json,zipfile,csv
from pathlib import Path
import numpy as np,pandas as pd,joblib
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score
CFG=json.loads(Path(__file__).with_name("protocol.json").read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,d):p.write_text(json.dumps(d,sort_keys=True,indent=2)+"\n")
def source(file,part):
    assert sha(file)==CFG["source_sha256"]
    with zipfile.ZipFile(file) as z:
        raw=z.read("aps_failure_"+part+"_set.csv")
    offset=raw.index(b"class,")
    df=pd.read_csv(io.BytesIO(raw[offset:]),na_values=["na"])
    assert len(df)==(60000 if part=="training" else 16000) and df.shape[1]==171 and set(df["class"])=={"neg","pos"}
    y=(df.pop("class")=="pos").to_numpy(dtype=np.int8);X=df.to_numpy(dtype=np.float64)
    assert not np.isinf(X).any()
    return X,y,list(df.columns)
def split(y):
    val=[]
    for label in (0,1):
        k=[int(x) for x in np.where(y==label)[0]]
        k.sort(key=lambda i:hashlib.sha256(f"42:{i}".encode()).digest())
        val+=k[:len(k)//5]
    va=np.array(sorted(val));tr=np.setdiff1d(np.arange(len(y)),va);return tr,va
def metrics(y,p,t,ap=None):
    q=p>=t;tp=int(np.sum(q&(y==1)));fp=int(np.sum(q&(y==0)));tn=int(np.sum(~q&(y==0)));fn=int(np.sum(~q&(y==1)))
    return {"rows":len(y),"positive":tp+fn,"negative":tn+fp,"threshold":float(t),"accuracy":(tp+tn)/len(y),"recall":tp/(tp+fn),"fpr":fp/(fp+tn),"precision":tp/max(1,tp+fp),"balanced_accuracy":.5*(tp/(tp+fn)+tn/(tn+fp)),"ap":float(average_precision_score(y,p)) if ap is None else ap,"tp":tp,"fp":fp,"tn":tn,"fn":fn,"benchmark_cost":10*fp+500*fn}
def choose(y,ps):
    all=[];summary={}
    for n,p in ps.items():
        ap=float(average_precision_score(y,p));cur=[dict(model=n,**metrics(y,p,i/100,ap)) for i in range(1,100)]
        all+=cur
        a=min(cur,key=lambda x:(-x["accuracy"],-x["ap"],x["model"],-x["threshold"]))
        feasible=[x for x in cur if x["recall"]>=.8 and x["fpr"]<=.05]
        g=min(feasible,key=lambda x:(x["benchmark_cost"],-x["ap"],x["model"],-x["threshold"])) if feasible else None
        summary[n]={"accuracy_best":a,"gate_best":g,"feasible_thresholds":len(feasible)}
    a=min(all,key=lambda x:(-x["accuracy"],-x["ap"],x["model"],-x["threshold"]))
    gs=[x for x in all if x["recall"]>=.8 and x["fpr"]<=.05]
    g=min(gs,key=lambda x:(x["benchmark_cost"],-x["ap"],x["model"],-x["threshold"])) if gs else None
    pick=lambda x:None if x is None else {"model":x["model"],"threshold":x["threshold"]}
    return summary,{"accuracy_choice":pick(a),"gate_choice":pick(g)}
def train(file,out):
    X,y,cols=source(file,"training");tr,va=split(y);w=X[tr]
    mask=(np.isnan(w).mean(axis=0)<=.5)&np.array([len(np.unique(c[np.isfinite(c)]))>1 for c in w.T])
    assert mask.any()
    estimators={"logistic":make_pipeline(SimpleImputer(strategy="median"),StandardScaler(),LogisticRegression(max_iter=1000,class_weight="balanced",random_state=42)),
                "hist_gradient":HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,l2_regularization=1.,class_weight="balanced",random_state=42)}
    prob={};prior=float(y[tr].mean())
    for n,m in estimators.items():
        m.fit(w[:,mask],y[tr]);prob[n]=m.predict_proba(X[va][:,mask])[:,1]
    prob["prior"]=np.full(len(va),prior)
    summary,picks=choose(y[va],prob)
    report={"source_train_rows":len(X),"train_rows":len(tr),"val_rows":len(va),"train_positive":int(y[tr].sum()),"val_positive":int(y[va].sum()),"raw_features":X.shape[1],"retained_features":int(mask.sum()),"train_missing_fraction":float(np.isnan(w).mean()),"validation":summary,"expected_selection":picks,"fits":len(estimators)}
    save(out/"validation.json",report);np.savez_compressed(out/"validation_predictions.npz",indices=va,y=y[va],**prob)
    joblib.dump({"models":estimators,"mask":mask,"columns":cols,"prior":prior},out/"trained.joblib",compress=3)
    return report
def test(file,out,choice):
    v=json.loads((out/"validation.json").read_text());assert choice==v["expected_selection"],"actual model choice violates preregistered policy"
    assert choice["accuracy_choice"] is not None
    fit=joblib.load(out/"trained.joblib") # only locally produced trusted artifact
    X,y,cols=source(file,"test");assert cols==fit["columns"]
    prob={"prior":np.full(len(y),fit["prior"])}
    selected={x["model"] for x in choice.values() if x}
    for n in selected-{"prior"}:prob[n]=fit["models"][n].predict_proba(X[:,fit["mask"]])[:,1]
    results={}
    for k,p in choice.items():results[k]=None if p is None else dict(model=p["model"],**metrics(y,prob[p["model"]],p["threshold"]))
    results["prior_baseline"]=dict(model="prior",**metrics(y,prob["prior"],.5))
    with (out/"test_predictions.csv").open("w",newline="") as f:
        names=sorted(prob);writer=csv.writer(f);writer.writerow(["original_test_row","label"]+[n+"_score" for n in names]);writer.writerows([[i,int(y[i])]+[float(prob[n][i]) for n in names] for i in range(len(y))])
    result={"selection":choice,"validation":v,"test":results,"scope":CFG["scope"]};save(out/"report.json",result);return result
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("mode",choices=["train","test"]);a.add_argument("--source",type=Path,required=True);a.add_argument("--out",type=Path,required=True);a.add_argument("--action",type=Path);z=a.parse_args();z.out.mkdir(parents=True,exist_ok=True)
    if z.mode=="train":assert not (z.out/"validation.json").exists();r=train(z.source,z.out)
    else:assert not (z.out/"report.json").exists();r=test(z.source,z.out,json.loads(z.action.read_text()))
    print(json.dumps(r,indent=2,sort_keys=True))
