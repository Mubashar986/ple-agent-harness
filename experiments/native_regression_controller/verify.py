"""Independent verification from the original measured XLS; no harness imports."""
import csv,hashlib,io,json,math,sys,zipfile
from pathlib import Path
from decimal import Decimal
import xlrd,numpy as np
from scipy.linalg import lstsq
original,root=map(Path,sys.argv[1:3])
require="--require-zip" in sys.argv
checks=[]
def check(name,ok):
    checks.append((name,bool(ok)))
    if not ok:raise AssertionError(name)
check("source archive",hashlib.sha256(original.read_bytes()).hexdigest()=="dad85d14de8aee4e07479daa774e6b569a313715b71a3b92c95a07cf91c2c9a7")
with zipfile.ZipFile(original) as z:s=xlrd.open_workbook(file_contents=z.read("Concrete_Data.xls")).sheet_by_index(0)
actual=[(float(s.cell_value(i,7)),float(s.cell_value(i,8))) for i in range(1,s.nrows)]
projected=io.StringIO();writer=csv.writer(projected,lineterminator="\n");writer.writerow(["age_days","strength_mpa"]);writer.writerows(actual)
digest=hashlib.sha256(projected.getvalue().encode()).hexdigest()
check("source projection",digest=="ede5e08e2cc0456d52009f711266be743484d72860bbeb0db85757b9288a1808")
groups={}
for i,(a,y) in enumerate(actual,1):
    k=int.from_bytes(hashlib.sha256(str(int(a)).encode()).digest(),"big")%10
    groups.setdefault("train" if k<6 else "validation" if k<8 else "test",[]).append((i,a,y))
def basis(a,m):
    if m=="mean":return [1.]
    if m=="linear_age":return [1.,a]
    if m=="linear_log_age":return [1.,math.log(a)]
    return [1.,math.log(a),math.log(a)**2]
def regression(train,test,m):
    mat=np.array([basis(a,m) for i,a,y in train])
    b=np.array([y for i,a,y in train])
    coef=lstsq(mat,b,lapack_driver="gelsy")[0]
    return [math.fsum(c*k for c,k in zip(coef,basis(a,m))) for i,a,y in test]
def measure(rows,p):
    errs=[y-x for (_,a,y),x in zip(rows,p)]
    return {"mae_mpa":math.fsum(map(abs,errs))/len(errs),"rmse_mpa":math.sqrt(math.fsum(x*x for x in errs)/len(errs))}
def close(a,b):return math.isclose(a,b,rel_tol=1e-8,abs_tol=1e-8)
r=json.loads((root/"regression-audit.json").read_text())
check("raw source hash",r["source_sha256"]==digest)
check("source URL",r["source_url"]=="https://doi.org/10.24432/C5PK67")
check("row count",r["rows"]==1030)
check("scope",r["scope"]=="Historical age-only regression; no concrete design, causal claim or certification.")
for group,rows in groups.items():
    check(group+" rows",len(rows)==r["split_rows"][group])
    check(group+" groups",len({a for _,a,_ in rows})==r["split_age_groups"][group])
for i,k in enumerate(groups):
    for j,l in enumerate(groups):
        if i<j:check(k+" disjoint "+l,not ({a for _,a,_ in groups[k]} & {a for _,a,_ in groups[l]}))
train,val,test=(groups[x] for x in ("train","validation","test"))
scores={m:measure(val,regression(train,val,m)) for m in ("mean","linear_age","linear_log_age","quadratic_log_age")}
for m,metrics in scores.items():
    for k,v in metrics.items():check("validation "+m+" "+k,close(v,r["validation"][m][k]))
win=min(scores,key=lambda m:(round(scores[m]["rmse_mpa"],9),m))
check("selection",r["chosen"]==win)
p=regression(train+val,test,win);b=regression(train+val,test,"mean")
for name,preds in [("selected_test",p),("mean_test",b)]:
    for k,v in measure(test,preds).items():check(name+" "+k,close(v,r[name][k]))
rows=list(csv.DictReader((root/"regression-predictions.csv").open()))
check("held count",len(rows)==len(test))
for row,(i,a,y),x,z in zip(rows,test,p,b):
    check("row identity:"+str(i),int(row["source_row"])==i and float(row["age_days"])==a)
    check("selected prediction:"+str(i),close(float(row["selected_prediction_mpa"]),x))
    check("mean prediction:"+str(i),close(float(row["mean_prediction_mpa"]),z))
if require:
    with zipfile.ZipFile(root/"regression-results.zip") as z:
        check("archive member names",z.namelist()==["regression-audit.json","regression-predictions.csv"])
        check("archive CRC",z.testzip() is None)
        for n in z.namelist():check("archive "+n,z.read(n)==(root/n).read_bytes())
print(json.dumps({"checks_passed":sum(v for _,v in checks),"checks_total":len(checks),"held_predictions":len(test),"audit":r,"archive_verified":require},indent=2))
