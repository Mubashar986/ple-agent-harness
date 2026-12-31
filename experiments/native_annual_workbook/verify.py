"""Read-only independent archive, pandas, OOXML/formula/cache and ZIP checks."""
import csv,zipfile,sys,io,json,hashlib,math
from pathlib import Path
from decimal import Decimal,localcontext
from xml.etree import ElementTree as ET
import pandas as pd
from openpyxl import load_workbook
source,root=map(Path,sys.argv[1:3]);sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(source.read_bytes())=="55fdb1acc25f05bd9c77aac285c424e9154ffb0dbf1bbadb56b69a1142231295"
a=json.loads((root/"emissions-audit.json").read_text())
assert a["source_url"]=="https://doi.org/10.24432/C5WC95" and a["units"]=="mg/m3"
def close(x,y):return math.isclose(float(x),float(y),rel_tol=1e-12,abs_tol=1e-10)
pools={k:[] for k in ("CO","NOX")};ref=[]
source_cells=0;aggregate_checks=0
with zipfile.ZipFile(source) as z,localcontext() as ctx:
    ctx.prec=50
    for i,y in enumerate(range(2011,2016)):
        original=z.read(f"gt_{y}.csv")
        raw=pd.read_csv(io.BytesIO(original),dtype=str,usecols=["CO","NOX"],keep_default_na=False)
        name=f"emissions_{y}.csv";projection_bytes=(root/name).read_bytes()
        projected=pd.read_csv(io.BytesIO(projection_bytes),dtype=str,keep_default_na=False)
        assert raw.equals(projected);source_cells+=len(raw)*2
        r=a["partitions"][i];assert r["source"]==name and r["year"]==y and r["rows"]==len(raw) and r["sha256"]==sha(projection_bytes)
        aggregate_checks+=4
        vals={"year":y,"n":len(raw)}
        for k in pools:
            col=list(map(Decimal,raw[k]));pools[k]+=col
            ex={"sum":sum(col),"min":min(col),"max":max(col),"mean":sum(col)/len(col)}
            assert all(close(r[k][n],v) for n,v in ex.items());aggregate_checks+=4
            vals[k]=ex
        ref.append(vals)
    actual={k:{"weighted":sum(col)/len(col),"unweighted":sum(x[k]["mean"] for x in ref)/len(ref)} for k,col in pools.items()}
assert len(a["partitions"])==5 and a["total_rows"]==36733 and source_cells==73466
for k,v in actual.items():
    assert close(a["pooled"][k]["row_weighted_mean"],v["weighted"]) and close(a["pooled"][k]["unweighted_year_mean"],v["unweighted"])
aggregate_checks+=6
book=(root/"emissions-summary.xlsx").read_bytes()
f=load_workbook(io.BytesIO(book),data_only=False,read_only=False)
v=load_workbook(io.BytesIO(book),data_only=True,read_only=False)
assert f.sheetnames==["Summary","Sources"] and v.sheetnames==f.sheetnames
assert f["Sources"]["B5"].value==a["source_url"]
assert "concentration" in f["Summary"]["B16"].value.lower()
formulas=0;cells=0;formula_values=0
for i,x in enumerate(ref,7):
    p=a["partitions"][i-7]
    expected=[x["year"],x["n"],x["CO"]["sum"],x["CO"]["min"],x["CO"]["max"],x["NOX"]["sum"],x["NOX"]["min"],x["NOX"]["max"],p["source"],p["sha256"]]
    got=[f["Sources"].cell(i,c).value for c in range(2,12)]
    for j,(g,e) in enumerate(zip(got,expected)):
        assert (g==e if j in (0,1,8,9) else close(g,e)),(i,j,g,e)
    cells+=10
    formulas_expected=[f"=Sources!B{i}",f"=Sources!C{i}",f'=IF(COUNT(Sources!C{i}:D{i})=2,IF(C{i}>0,Sources!D{i}/C{i},"n.a."),"n.a.")',f'=IF(COUNT(Sources!C{i},Sources!G{i})=2,IF(C{i}>0,Sources!G{i}/C{i},"n.a."),"n.a.")']
    assert [f["Summary"].cell(i,c).value for c in range(2,6)]==formulas_expected;formulas+=4
    for j,e in enumerate([x["year"],x["n"],x["CO"]["mean"],x["NOX"]["mean"]],2):assert close(v["Summary"].cell(i,j).value,e);formula_values+=1
assert f["Summary"]["C13"].value=="=SUM(C7:C11)" and v["Summary"]["C13"].value==36733;formulas+=1;formula_values+=1
for c,src,k in [("D","D","CO"),("E","G","NOX")]:
    assert f["Summary"][c+"13"].value==f'=IF(AND(COUNT(Sources!C7:C11)=5,MIN(Sources!C7:C11)>0,COUNT(Sources!{src}7:{src}11)=5),SUM(Sources!{src}7:{src}11)/C13,"n.a.")'
    assert f["Summary"][c+"14"].value==f'=IF(COUNT({c}7:{c}11)=5,AVERAGE({c}7:{c}11),"n.a.")'
    assert close(v["Summary"][c+"13"].value,actual[k]["weighted"]) and close(v["Summary"][c+"14"].value,actual[k]["unweighted"])
    formulas+=2;formula_values+=2
for s in v:
    assert not any(c.data_type=="e" for row in s for c in row)
with zipfile.ZipFile(io.BytesIO(book)) as z:
    assert z.testzip() is None and not any("vbaProject" in n or "externalLinks" in n for n in z.namelist())
    ns="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    for name in ["xl/worksheets/sheet1.xml","xl/worksheets/sheet2.xml"]:
        x=ET.fromstring(z.read(name))
        for tag in ["hyperlinks","printOptions","pageMargins","pageSetup"]:assert len(x.findall(ns+tag))<=1
archive_members=0
if (root/"emissions-results.zip").is_file():
    archive=(root/"emissions-results.zip").read_bytes()
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        names=["emissions-audit.json","emissions-summary.xlsx"]
        assert z.namelist()==names and z.testzip() is None and all(z.read(n)==(root/n).read_bytes() for n in names)
    archive_members=2
elif "--allow-partial" not in sys.argv:raise AssertionError("missing required ZIP")
print(json.dumps({"rows":36733,"source_cells_verified":source_cells,"audit_aggregate_checks":aggregate_checks,
 "workbook_source_cells_verified":cells,"exact_formula_strings_verified":formulas,"formula_cached_values_verified":formula_values,
 "sheets":f.sheetnames,"archive_members_verified":archive_members,"no_cached_formula_errors":True,"weighted_means":{k:str(x["weighted"]) for k,x in actual.items()},"equal_year_means":{k:str(x["unweighted"]) for k,x in actual.items()}},indent=2,sort_keys=True))
