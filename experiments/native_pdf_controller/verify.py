"""Independent verifier: original XLS, sum-of-squares variance, exact PDF rows and ZIP member."""
import csv,hashlib,io,json,sys,zipfile
from pathlib import Path
from decimal import Decimal,localcontext
import xlrd
from pypdf import PdfReader
source,root=map(Path,sys.argv[1:3])
assert hashlib.sha256(source.read_bytes()).hexdigest()=="dad85d14de8aee4e07479daa774e6b569a313715b71a3b92c95a07cf91c2c9a7"
with zipfile.ZipFile(source) as z: sheet=xlrd.open_workbook(file_contents=z.read("Concrete_Data.xls")).sheet_by_index(0)
assert sheet.nrows==1031
data={name:[Decimal(str(sheet.cell_value(i,col))) for i in range(1,sheet.nrows)] for name,col in [("age_days",7),("strength_mpa",8)]}
with (root/"concrete-measurements.csv").open() as f:rows=list(csv.DictReader(f))
assert len(rows)==1030
assert all(Decimal(row[name])==data[name][i] for i,row in enumerate(rows) for name in data)
pdf=(root/"concrete-report.pdf").read_bytes()
r=PdfReader(io.BytesIO(pdf),strict=True)
assert len(r.pages)==1
text=r.pages[0].extract_text()
tokens=text.split()
result={}
with localcontext() as ctx:
    ctx.prec=60
    for name,values in data.items():
        n=len(values); total=sum(values); squares=sum(x*x for x in values)
        sd=((squares-total*total/n)/(n-1)).sqrt()
        expected=[str(n),f"{total/n:.6f}",f"{min(values):.6f}",f"{max(values):.6f}",f"{sd:.6f}"]
        idx=tokens.index(name)
        assert tokens[idx+1:idx+6]==expected,(name,tokens[idx+1:idx+6],expected)
        result[name]=dict(zip(["count","mean","min","max","sample_sd"],expected))
assert "https://doi.org/10.24432/C5PK67" in text
assert hashlib.sha256((root/"concrete-measurements.csv").read_bytes()).hexdigest() in text
assert "Descriptive only." in text and "safety certification." in text
archive=(root/"concrete-deliverables.zip").read_bytes()
with zipfile.ZipFile(io.BytesIO(archive)) as z:
    assert z.namelist()==["concrete-report.pdf"] and z.testzip() is None
    assert z.read("concrete-report.pdf")==pdf
print(json.dumps({"original_source_rows":1030,"source_cells_verified":2060,"statistical_fields_verified":10,"source_and_limitation_text_verified":True,"pdf_pages":1,"pdf_bytes":len(pdf),"pdf_sha256":hashlib.sha256(pdf).hexdigest(),"archive_members":1,"archive_bytes":len(archive),"archive_sha256":hashlib.sha256(archive).hexdigest(),"statistics":result},indent=2,sort_keys=True))
