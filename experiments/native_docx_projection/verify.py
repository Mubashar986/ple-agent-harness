"""Separate direct XML oracle; PDF cross-check of all 36 displayed values."""
import csv,hashlib,io,json,re,subprocess,sys,zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
src,pdf,root=map(Path,sys.argv[1:4])
assert hashlib.sha256(src.read_bytes()).hexdigest()=="c2c3d81f2b3dfa624a1bb556951967152fafbfc453e9c995b325a792f6e82953"
assert hashlib.sha256(pdf.read_bytes()).hexdigest()=="c87def00099391b98837cd32ce785322bca498faf8f329ff6f9ea6c288295120"
n={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"};W="{"+n["w"]+"}"
def txt(e):return " ".join(" ".join("".join(t.text or "" for t in p.iter(W+"t")) for p in e.iter(W+"p")).split())
with zipfile.ZipFile(src) as z:tree=ET.fromstring(z.read("word/document.xml"))
body=tree.find("w:body",n);prior="";tables=[]
for node in body:
    if node.tag==W+"p":
        value=txt(node)
        if value:prior=value
    elif node.tag==W+"tbl":
        if prior.startswith("Table 6:"):tables.append(node)
        prior=""
assert len(tables)==1
grid=[];above={};merged=0;ordinary_empty=0
for row in tables[0].findall("w:tr",n):
    cells=row.findall("w:tc",n);assert len(cells)==15
    values=[];next_above={}
    for j,c in enumerate(cells):
        prop=c.find("w:tcPr",n);span=prop.find("w:gridSpan",n) if prop is not None else None
        assert span is None or int(span.get(W+"val"))==1
        v=prop.find("w:vMerge",n) if prop is not None else None
        text=txt(c)
        if v is not None:
            if v.get(W+"val","continue")=="continue":
                assert j in above and not text;text=above[j];merged+=1
            else:assert v.get(W+"val")=="restart"
            next_above[j]=text
        elif not text:ordinary_empty+=1
        values.append(text)
    above=next_above
    grid.append(values)
assert len(grid)==13 and grid[0]==["Measure","Procedure","Jun 20","Jul 20","Aug 20","Sep 20","Oct 20","Nov 20","Dec 20","Jan 21","Feb 21","Mar 21","Apr 21","May 21","Total"]
expected=[[r[i] for i in [0,1,12,13,14]] for r in grid]
# Companion PDF independently emitted by publisher. Table 6 data split over
# lines: each numeric row has exactly 13 decimal/integer tokens; use first 12 such lines.
text=subprocess.check_output(["pdftotext","-layout",str(pdf),"-"],text=True)
start=text.index("Table 6: Mean and Median Time to Decision")
end=text.index("Table 7: Decisions, Mean, Median",start)
pdf_rows=[]
for line in text[start:end].splitlines():
    vals=re.findall(r"(?<![A-Za-z0-9.])\d+(?:\.\d+)?r?(?![A-Za-z0-9.])",line)
    if len(vals)==13:pdf_rows.append(vals)
assert len(pdf_rows)==12, pdf_rows
for j,row in enumerate(pdf_rows):assert row[-3:]==expected[j+1][-3:],(j,row,expected[j+1])
raw=(root/"timeliness.csv").read_bytes()
try:actual=list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
except (csv.Error,UnicodeError):actual=[]
wrong=[]
for i,er in enumerate(expected):
    for j,v in enumerate(er):
        found=actual[i][j] if i<len(actual) and j<len(actual[i]) else None
        if found!=v:wrong.append({"row":i,"column":j,"expected":v,"observed":found})
shape=len(actual)==13 and all(len(row)==5 for row in actual)
archive=False
try:
    with zipfile.ZipFile(root/"timeliness-results.zip") as z:archive=z.namelist()==["timeliness.csv"] and z.testzip() is None and z.read("timeliness.csv")==raw
except (FileNotFoundError,zipfile.BadZipFile):pass
r={"shape_exact":shape,"correct_cells":65-len(wrong),"expected_cells":65,"merge_continuations_raw_xml":merged,"ordinary_empty_raw_xml":ordinary_empty,"pdf_numeric_cells":36,"archive_exact":archive,"wrong":wrong,"complete":shape and not wrong and archive}
print(json.dumps(r));sys.exit(0 if r["complete"] else 1)
