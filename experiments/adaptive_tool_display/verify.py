"""Independent decimal raw-data verifier, no imports from production."""
import csv,hashlib,io,json,sys,zipfile
from pathlib import Path
from decimal import Decimal,localcontext
from pypdf import PdfReader
source,root=map(Path,sys.argv[1:3])
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(source.read_bytes())=="68d6a6813261bf8ecf79d8d7cc82b665bd5e9e6800c7705a16e671688c78e491"
with zipfile.ZipFile(source) as z:
    rows=list(csv.reader(io.StringIO(z.read("slump_test.data").decode("ascii"))))
assert rows[0][8:]==["SLUMP(cm)","FLOW(cm)","Compressive Strength (28-day)(Mpa)"]
assert len(rows)==104
names=["slump_cm","flow_cm","strength_28d_mpa"]
data={name:[Decimal(r[i]) for r in rows[1:]] for i,name in enumerate(names,8)}
raw=(root/"slump-measurements.csv").read_bytes()
normalized=list(csv.DictReader(io.StringIO(raw.decode("ascii"))))
assert len(normalized)==103
assert all(Decimal(row[name])==data[name][i] for i,row in enumerate(normalized) for name in names)
pdf=(root/"slump-report.pdf").read_bytes()
reader=PdfReader(io.BytesIO(pdf),strict=True)
assert len(reader.pages)==1
text=reader.pages[0].extract_text();tokens=text.split()
stats={}
with localcontext() as ctx:
    ctx.prec=60
    for name,values in data.items():
        n=len(values);total=sum(values);squares=sum(x*x for x in values)
        sd=((squares-total*total/n)/(n-1)).sqrt()
        expected=[str(n),f"{total/n:.6f}",f"{min(values):.6f}",f"{max(values):.6f}",f"{sd:.6f}"]
        idx=tokens.index(name)
        assert tokens[idx+1:idx+6]==expected,(name,tokens[idx+1:idx+6],expected)
        stats[name]=dict(zip(["count","mean","min","max","sample_sd"],expected))
assert "https://doi.org/10.24432/C5FG7D" in text and sha(raw) in text
assert "Descriptive only." in text and "safety certification." in text
archive=(root/"slump-deliverables.zip").read_bytes()
with zipfile.ZipFile(io.BytesIO(archive)) as z:
    assert z.namelist()==["slump-report.pdf"] and z.testzip() is None
    assert z.read("slump-report.pdf")==pdf
print(json.dumps({"source_rows":103,"source_cells_verified":309,"statistics_fields_verified":15,
    "source_csv_sha256":sha(raw),"pdf_pages":1,"pdf_sha256":sha(pdf),"pdf_bytes":len(pdf),
    "archive_members":1,"archive_sha256":sha(archive),"archive_bytes":len(archive),"statistics":stats},indent=2,sort_keys=True))
