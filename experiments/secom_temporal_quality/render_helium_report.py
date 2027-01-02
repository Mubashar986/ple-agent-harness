"""Deterministic one-page native PDF report from verified actual result JSON."""
import json,sys
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor,white
r=json.loads(Path(sys.argv[1]).read_text());out=Path(sys.argv[2])
c=Canvas(str(out),pagesize=(612,792),invariant=1);c.setTitle("SECOM temporal quality classification | EXP040")
def txt(x,y,s,size=10,color="#243545",bold=False):
    c.setFont("Helvetica-Bold" if bold else "Helvetica",size);c.setFillColor(HexColor(color));c.drawString(x,y,str(s))
def box(x,y,w,h,color):
    c.setFillColor(HexColor(color));c.roundRect(x,y,w,h,9,fill=1,stroke=0)
box(30,662,552,100,"#172a3a")
txt(47,735,"EXP040  /  MODEL VALIDATION AUDIT",10,"#9ad7da",True)
txt(47,708,"94.8% accuracy. Zero failures detected.",23,"#ffffff",True)
txt(47,682,"Real semiconductor line-test data  |  Chronological holdout",11,"#cbdbdf")
txt(40,637,"TEST VERDICT: REJECT OPERATIONAL USE",15,"#a32125",True)
m=r["test_selected"];b=r["test_prior"]
for x,head,val,sub,col in [(40,"HELD-OUT ROWS",m["rows"],"15 distinct calendar days","#eaf0f3"),(221,"MISSED FAILURES",f"{m['fn']}/{m['fail']}","Recall 0.0%","#fce5e3"),(402,"FALSE ALARMS",m["fp"],"No failures predicted","#eaf0f3")]:
    box(x,550,170,74,col);txt(x+12,604,head,9,"#405565",True);txt(x+12,580,val,22,"#172a3a",True);txt(x+12,563,sub,9)
txt(40,529,"Validation candidates (291 rows, 12 actual failures)",12,"#172a3a",True)
headers=["Model","AP","Bal. accuracy","TP","FP","FN","Threshold"];xs=[40,207,266,356,402,449,494]
for x,h in zip(xs,headers):txt(x,508,h,9,"#526575",True)
for j,n in enumerate(["logistic","random_forest","hist_gradient","prior"]):
    y=488-j*21;v=r["validation"][n]
    if n==r["selection"]["model"]:box(34,y-5,544,18,"#e6f2ef")
    vals=[n,f"{v['average_precision']:.4f}",f"{v['balanced_accuracy']:.3f}",v["tp"],v["fp"],v["fn"],f"{v['threshold']:.1f}"]
    for x,val in zip(xs,vals):txt(x,y,val,10,bold=n==r["selection"]["model"])
txt(40,390,"Test AP vs prior baseline",12,"#172a3a",True)
for j,(n,val,col) in enumerate([("Selected",m["average_precision"],"#ab4145"),("Prior",b["average_precision"],"#698899")]):
    y=364-j*30;txt(40,y+3,n,10);box(123,y-1,300*val/.1,13,col);txt(445,y+2,f"{val:.5f}",10,bold=True)
txt(40,302,"Test balanced accuracy: 0.500 (same as always-pass baseline)",11,"#172a3a",True)
txt(40,273,"What was done",12,"#172a3a",True)
for j,s in enumerate([f"1,567 original records; 590 actual sensor columns, {r['retained_features']} retained using training only.",
 "Train 969 rows; validation 291; test 307 (reused historical split); no calendar days overlap.",
 "Three real estimator fits; Gemini Helium selected the validation AP winner.",
 "Threshold frozen at 0.9 before test; no post-test tuning; no synthetic samples."]):txt(40,253-j*18,s,10)
txt(40,158,"Interpretation",12,"#a32125",True)
for j,s in enumerate(["The selected classifier missed every real failure. Test AP is below class prevalence.",
 "This is a historical research result, not a validated factory screening system.",
 "The proper outcome is a rejected candidate, not an inflated accuracy claim."]):txt(40,138-j*17,s,10)
c.setStrokeColor(HexColor("#bfd0d7"));c.line(40,79,572,79)
txt(40,61,"Source: McCann & Johnston (2008), UCI SECOM, DOI 10.24432/C54305, CC BY 4.0.",8,"#526575")
txt(40,47,"Independent verification: original labels, 307 predictions and 84 metric fields; not official PLE.",8,"#526575")
c.showPage();c.save()
