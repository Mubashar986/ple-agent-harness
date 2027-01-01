"""Independent original workbook oracle, not the renderer's compute_stats."""
import hashlib,io,math,statistics,sys,zipfile,csv,json
from pathlib import Path
from xml.etree import ElementTree as ET
from openpyxl import load_workbook
a,root=map(Path,sys.argv[1:3])
assert hashlib.sha256(a.read_bytes()).hexdigest()=="cc7b2a4977c0a44e8221c91d9a7e5746b3c68186cff7e5c61c70af6432b98c7a"
with zipfile.ZipFile(a) as z:w=load_workbook(io.BytesIO(z.read("CCPP/Folds5x2_pp.xlsx")),read_only=True,data_only=True)
rows=iter(w.worksheets[0].values);assert next(rows)==("AT","V","AP","RH","PE")
original=[(float(r[0]),float(r[4])) for r in rows];w.close()
assert len(original)==9568
raw=(root/"measurements.csv").read_bytes()
rec=list(csv.DictReader(io.StringIO(raw.decode())))
assert len(rec)==len(original)
for row,(at,pe) in zip(rec,original):
    assert float(row["temperature_degC"])==at and float(row["output_MW"])==pe
n={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
doc=(root/"measurement-memo.docx").read_bytes()
with zipfile.ZipFile(io.BytesIO(doc)) as z:
    assert z.testzip() is None
    assert "[Content_Types].xml" in z.namelist()
    assert "word/vbaProject.bin" not in z.namelist()
    tree=ET.fromstring(z.read("word/document.xml"))
    assert tree.find(".//w:drawing",n) is None
    tables=tree.findall(".//w:tbl",n);assert len(tables)==1
    def contents(t):return "".join(x.text or "" for x in t.findall(".//w:t",n))
    matrix=[[contents(c) for c in row.findall("w:tc",n)] for row in tables[0].findall("w:tr",n)]
    assert matrix[0]==["Variable (unit in name)","Count","Mean","Min","Max","Sample SD"]
    assert len(matrix)==3
    exact=[]
    for i,variable in enumerate(("temperature_degC","output_MW")):
        arr=[r[i] for r in original]
        row=matrix[i+1];assert row[:2]==[variable,str(len(arr))]
        expected=[math.fsum(arr)/len(arr),min(arr),max(arr),statistics.stdev(arr)]
        for v,e in zip(row[2:],expected):assert abs(float(v)-e)<=0.000000501 and len(v.split(".")[1])==6
        exact.append(row)
    text=contents(tree)
    for s in (hashlib.sha256(raw).hexdigest(),"measurements.csv","https://doi.org/10.24432/C5002N","Descriptive only","n-1","six decimal places"):assert s in text
with zipfile.ZipFile(root/"measurement-results.zip") as z:
    assert z.namelist()==["measurement-memo.docx"] and z.testzip() is None and z.read("measurement-memo.docx")==doc
print(json.dumps({"original_measurement_cells_verified":19136,"table_cells_verified":18,"provenance_and_limits_checks":6,"rows":9568,"table":exact,"archive_exact":True,"native_editable_table":True,"source_sha256":hashlib.sha256(raw).hexdigest(),"docx_sha256":hashlib.sha256(doc).hexdigest()}))
