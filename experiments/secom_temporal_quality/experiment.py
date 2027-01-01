"""Real-only, bounded temporal classification engine. Test access occurs only after model choice."""
import argparse,csv,hashlib,io,json,math,os,re,zipfile
from pathlib import Path
from datetime import datetime
import numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier,HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score,balanced_accuracy_score,confusion_matrix
import joblib
CFG=json.loads(Path(__file__).with_name("protocol.json").read_text())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def saved(path,d):path.write_text(json.dumps(d,indent=2,sort_keys=True)+"\n")
def load(file):
    assert digest(file)==CFG["source_sha256"]
    with zipfile.ZipFile(file) as z:
        X=np.loadtxt(io.BytesIO(z.read("secom.data")),dtype=np.float64)
        lab=[re.fullmatch(r'(-?1) "([^"]+)"',x) for x in z.read("secom_labels.data").decode().splitlines()]
        assert all(lab)
    y=np.array([int(r[1])==1 for r in lab],dtype=np.int8)
    dates=np.array([datetime.strptime(r[2],"%d/%m/%Y %H:%M:%S") for r in lab])
    assert X.shape==(1567,590) and len(y)==len(dates)==len(X) and not np.isinf(X).any()
    order=np.array(sorted(range(len(dates)),key=lambda i:(dates[i],i)))
    dates=dates[order];X=X[order];y=y[order]
    days=np.array([x.date().isoformat() for x in dates]);u,c=np.unique(days,return_counts=True);cum=np.cumsum(c)
    a=u[np.searchsorted(cum,0.6*len(X))];b=u[np.searchsorted(cum,0.8*len(X))]
    splits=[np.where(days<=a)[0],np.where((days>a)&(days<=b))[0],np.where(days>b)[0]]
    assert all(len(s)>0 for s in splits)
    return X,y,dates,order,splits
def profile(X,y,dates,splits):
    tr,va,te=splits;miss=np.isnan(X[tr]).mean(axis=0)
    const=np.array([len(np.unique(c[np.isfinite(c)]))<=1 for c in X[tr].T])
    return {"source_rows":len(X),"measured_features":X.shape[1],"source_documentation_features":591,"raw_columns_note":"actual matrix has 590 feature columns; labels file supplies target and timestamp separately",
        "train_rows":len(tr),"validation_rows":len(va),"test_rows":len(te),"train_fail":int(y[tr].sum()),"train_pass":int(len(tr)-y[tr].sum()),
        "train_missing_fraction":float(np.isnan(X[tr]).mean()),"train_all_null_columns":int((miss==1).sum()),"train_constant_or_all_null_columns":int(const.sum()),
        "eligible_features_by_missing_cutoff":{str(t):int(((miss<=t)&~const).sum()) for t in (.3,.5,1.)},
        "split_ranges":[{"label":n,"first":dates[s[0]].date().isoformat(),"last":dates[s[-1]].date().isoformat(),"rows":len(s)} for n,s in zip(("train","validation","test"),splits)]}
def metrics(y,p,t):
    pred=(p>=t).astype(int);tn,fp,fn,tp=map(int,confusion_matrix(y,pred,labels=[0,1]).ravel())
    return {"rows":len(y),"fail":int(y.sum()),"pass":int(len(y)-y.sum()),"threshold":float(t),"average_precision":float(average_precision_score(y,p)),
            "balanced_accuracy":float(balanced_accuracy_score(y,pred)),"accuracy":float((pred==y).mean()),"precision":tp/max(1,tp+fp),"recall":tp/max(1,tp+fn),"false_positive_rate":fp/max(1,fp+tn),"tn":tn,"fp":fp,"fn":fn,"tp":tp}
def threshold(y,p):
    return max((i/10 for i in range(1,10)),key=lambda t:(balanced_accuracy_score(y,p>=t),t))
def validate_plan(p):
    assert type(p) is dict and set(p)=={"models","missing_cutoff"} and type(p["models"]) is list and 2<=len(p["models"])<=3
    assert len(set(p["models"]))==len(p["models"]) and set(p["models"])<={"logistic","random_forest","hist_gradient"} and p["missing_cutoff"] in (.3,.5,1.)
def train(X,y,splits,p,out):
    validate_plan(p);tr,va,_=splits
    assert len(np.unique(y[tr]))==len(np.unique(y[va]))==2
    a=X[tr];mask=(np.isnan(a).mean(axis=0)<=p["missing_cutoff"])&np.array([len(np.unique(c[np.isfinite(c)]))>1 for c in a.T])
    assert mask.any()
    candidates={
      "logistic":lambda:make_pipeline(SimpleImputer(strategy="median"),StandardScaler(),LogisticRegression(max_iter=2000,class_weight="balanced",random_state=42)),
      "random_forest":lambda:make_pipeline(SimpleImputer(strategy="median"),RandomForestClassifier(n_estimators=200,max_depth=6,class_weight="balanced_subsample",random_state=42,n_jobs=1)),
      "hist_gradient":lambda:HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,l2_regularization=1.,class_weight="balanced",random_state=42)}
    scores={};probs={};models={}
    for name in p["models"]:
        m=candidates[name]();m.fit(X[tr][:,mask],y[tr]);q=m.predict_proba(X[va][:,mask])[:,1];t=threshold(y[va],q)
        models[name]=m;probs[name]=q;scores[name]=metrics(y[va],q,t)
    prior=float(y[tr].mean());scores["prior"]=metrics(y[va],np.full(len(va),prior),.5)
    winner=sorted(p["models"],key=lambda n:(-scores[n]["average_precision"],n))[0]
    joblib.dump({"models":models,"mask":mask,"prior":prior,"plan":p},out/"trained.joblib",compress=3)
    v={"validation":scores,"selection_rule":"highest candidate average_precision; lexical tie; threshold maximizes validation balanced accuracy on .1.. .9, highest threshold on tie","retained_features":int(mask.sum()),"expected_selection":{"model":winner,"threshold":scores[winner]["threshold"]}}
    saved(out/"validation.json",v);saved(out/"plan.json",p);np.savez_compressed(out/"validation_predictions.npz",y=y[va],**probs);return v
def evaluate(X,y,dates,order,splits,choice,out):
    v=json.loads((out/"validation.json").read_text());assert choice==v["expected_selection"],"model choice violates frozen validation-only rule"
    tr,va,te=splits
    # trusted, locally trained estimators only (no user or model-generated pickle).
    fit=joblib.load(out/"trained.joblib");m=fit["models"][choice["model"]];p=m.predict_proba(X[te][:,fit["mask"]])[:,1]
    prior=np.full(len(te),fit["prior"]);t=choice["threshold"]
    rows=[{"original_row":int(order[i]),"timestamp":dates[i].isoformat(),"label":int(y[i]),"score":float(q),"prediction":int(q>=t),"prior_score":float(b)} for i,q,b in zip(te,p,prior)]
    with (out/"test_predictions.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    report={"source_sha256":CFG["source_sha256"],"selection":choice,"retained_features":v["retained_features"],"fit_count":len(fit["models"]),
            "profile":profile(X,y,dates,splits),"validation":v["validation"],"test_selected":metrics(y[te],p,t),"test_prior":metrics(y[te],prior,.5),
            "caution":"historical held-out line-test labels; no operational screening, causal or future-factory claim"}
    saved(out/"selection.json",choice);saved(out/"report.json",report);return report
def main():
    a=argparse.ArgumentParser();a.add_argument("mode",choices=["profile","train","evaluate"]);a.add_argument("--source",type=Path,required=True);a.add_argument("--out",type=Path,required=True);a.add_argument("--action",type=Path)
    z=a.parse_args();z.out.mkdir(parents=True,exist_ok=True);X,y,dates,order,s=load(z.source)
    if z.mode=="profile":
        d=profile(X,y,dates,s);saved(z.out/"profile.json",d)
    else:
        p=json.loads(z.action.read_text())
        if z.mode=="train":
            assert not (z.out/"validation.json").exists(),"no retuning"
            d=train(X,y,s,p,z.out)
        else:
            assert not (z.out/"report.json").exists(),"test already evaluated"
            d=evaluate(X,y,dates,order,s,p,z.out)
    print(json.dumps(d,indent=2,sort_keys=True))
if __name__=="__main__":main()
