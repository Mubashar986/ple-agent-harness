"""Real source-derived physical cell projection for both arms; no expanded answer."""
from pathlib import Path
import hashlib,sys
from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
p,out=map(Path,sys.argv[1:3])
assert hashlib.sha256(p.read_bytes()).hexdigest()=="c2c3d81f2b3dfa624a1bb556951967152fafbfc453e9c995b325a792f6e82953"
d=Document(p);prior="";matches=[]
def clean(x):return " ".join(x.split())
for e in d._element.body:
    if e.tag==qn("w:p"):
        t=clean(Paragraph(e,d).text)
        if t:prior=t
    elif e.tag==qn("w:tbl"):
        if prior.startswith("Table 6:"):matches.append((prior,Table(e,d)))
        prior=""
assert len(matches)==1
caption,t=matches[0];columns=[0,1,12,13,14]
lines=[caption,"Physical cells in source order. [MERGE_FROM_ABOVE] = explicit vertical merge continuation. [EMPTY] = actual ordinary empty cell. Delimiter | separates physical cells. No data reconstructed."]
for row in t.rows:
    assert len(row._tr.tc_lst)==15 and all(c.grid_span==1 for c in row._tr.tc_lst)
    parts=[]
    for i in columns:
        c=row._tr.tc_lst[i]
        text=clean(" ".join("".join(t.text or "" for t in par.xpath(".//w:t")) for par in c.xpath("./w:p")))
        if c.vMerge=="continue":text="[MERGE_FROM_ABOVE]"
        elif not text:text="[EMPTY]"
        parts.append(text)
    lines.append(" | ".join(parts))
out.write_text("\n".join(lines)+"\n")
print(hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size)
