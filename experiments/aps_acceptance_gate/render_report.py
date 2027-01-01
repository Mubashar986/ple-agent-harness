"""One-page research audit. The benchmark metrics are historical, not operational advice."""
import json,sys
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
r=json.loads(Path(sys.argv[1]).read_text());c=Canvas(sys.argv[2],pagesize=(612,792),invariant=1);c.setTitle("EXP041: Cost-aware classification research audit")
a=r["test"]["accuracy_choice"];g=r["test"]["gate_choice"];b=r["test"]["prior_baseline"]
def txt(x,y,s,size=10,color="#263949",bold=False):
    c.setFont("Helvetica-Bold" if bold else "Helvetica",size);c.setFillColor(HexColor(color));c.drawString(x,y,str(s))
def box(x,y,w,h,col):
    c.setFillColor(HexColor(col));c.roundRect(x,y,w,h,8,fill=1,stroke=0)
box(30,657,552,105,"#142d3d");txt(46,738,"EXP041 / HISTORICAL CLASSIFICATION RESEARCH",10,"#b1dad9",True)
txt(46,710,"Accuracy is not the same as decision quality.",21,"#ffffff",True)
txt(46,684,"16,000 held-out records  |  375 positive-class records",11,"#dbe9e9")
txt(40,629,"Two policies. Same classifier. Different thresholds.",13,bold=True)
for j,(title,val,sub,col) in enumerate([("MISSED POSITIVES",f"{a['fn']} to {g['fn']}","Accuracy vs research gate","#fce5e3"),("BENCHMARK COST",f"{100*(1-g['benchmark_cost']/a['benchmark_cost']):.1f}% lower","Published scoring units","#e8f2ed"),("GATE RECALL",f"{100*g['recall']:.1f}%","Test false positives: "+str(g["fp"]),"#e9f0f4")]):
    x=40+j*181;box(x,548,170,70,col);txt(x+12,598,title,9,bold=True);txt(x+12,576,val,20,bold=True);txt(x+12,559,sub,9)
txt(40,525,"Locked test comparison",13,bold=True)
xs=[40,230,349,470]
for x,h in zip(xs,["Metric","Accuracy policy","Research gate","Prior"]):txt(x,502,h,10,"#526675",True)
rows=[("Threshold",f"{a['threshold']:.2f}",f"{g['threshold']:.2f}",f"{b['threshold']:.2f}"),("Accuracy",f"{100*a['accuracy']:.2f}%",f"{100*g['accuracy']:.2f}%",f"{100*b['accuracy']:.2f}%"),("Recall",f"{100*a['recall']:.2f}%",f"{100*g['recall']:.2f}%",f"{100*b['recall']:.2f}%"),("False-positive rate",f"{100*a['fpr']:.2f}%",f"{100*g['fpr']:.2f}%",f"{100*b['fpr']:.2f}%"),("False negatives",a["fn"],g["fn"],b["fn"]),("False positives",a["fp"],g["fp"],b["fp"]),("Benchmark cost",f"{a['benchmark_cost']:,}",f"{g['benchmark_cost']:,}",f"{b['benchmark_cost']:,}")]
for j,row in enumerate(rows):
    y=482-j*23
    if j%2==0:box(34,y-6,545,19,"#edf3f5")
    for x,s in zip(xs,row):txt(x,y,s,11)
txt(40,302,"Research policy and evidence",12,bold=True)
for j,s in enumerate(["Before test, two genuine Gemini responses chose the exact locked policies.",
 "48,000 training rows; 12,000 validation rows; prescribed 16,000-row test.",
 "Two fitted classical estimators; 161 retained of 170 measured features.",
 "The research gate required validation recall >=80% and FPR <=5%.",
 "Among feasible validation thresholds, minimize published score 10 FP + 500 FN."]):txt(40,282-j*17,s,10)
txt(40,175,"What this does not prove",12,"#a32125",True)
for j,s in enumerate(["Historical benchmark only. Not a vehicle fault diagnosis or safety recommendation.",
 "No vehicle IDs or chronology available; group independence is unverified.",
 "Benchmark scoring units are not actual money saved or deployment benefits."]):txt(40,154-j*17,s,10)
c.setStrokeColor(HexColor("#c3d1d5"));c.line(40,80,572,80)
txt(40,61,"Source: Scania CV AB (2016), UCI APS Failure at Scania Trucks, DOI 10.24432/C51S51.",8,"#526675")
txt(40,48,"No synthetic records. Actual original labels and predictions independently verified. Not official PLE.",8,"#526675")
c.showPage();c.save()
