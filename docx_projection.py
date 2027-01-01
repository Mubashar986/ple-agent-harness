"""Source-bound native DOCX table projection. No external resource loading."""
from __future__ import annotations
import csv,hashlib,io,re,zipfile
from pathlib import PurePosixPath

MAX_DOCX=2_000_000
MAX_UNPACKED=20_000_000

def clean(s):return " ".join(s.split())

def checked_docx(raw):
    if len(raw)>MAX_DOCX:raise ValueError("DOCX source too large")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(infos)>512 or len(names)!=len(set(names)) or sum(i.file_size for i in infos)>MAX_UNPACKED:raise ValueError("DOCX package bounds")
        if any(PurePosixPath(n).is_absolute() or ".." in PurePosixPath(n).parts or "\\" in n for n in names):raise ValueError("unsafe DOCX package member")
        if any(n.lower().endswith("vbaproject.bin") for n in names):raise ValueError("macros not supported")
        if "[Content_Types].xml" not in names or "word/document.xml" not in names:raise ValueError("not a native DOCX")
        for i in infos:
            if i.filename.lower().endswith((".xml",".rels")):
                text=z.read(i)
                if b"<!DOCTYPE" in text.upper() or b"<!ENTITY" in text.upper():raise ValueError("DTD/entity not supported")
        if z.testzip():raise ValueError("invalid ZIP member CRC")
    from docx import Document
    return Document(io.BytesIO(raw))

def project_docx(raw,caption_prefix,columns):
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    from docx.oxml.ns import qn
    if type(caption_prefix) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 :._-]{1,100}",caption_prefix):raise ValueError("invalid caption prefix")
    if type(columns) is not list or not 1<=len(columns)<=12 or any(type(x) is not str or not 1<=len(x)<=80 or clean(x)!=x for x in columns) or len(set(columns))!=len(columns):raise ValueError("invalid column selection")
    doc=checked_docx(raw);prior="";matches=[]
    for node in doc._element.body:
        if node.tag==qn("w:p"):
            p=clean(Paragraph(node,doc).text)
            if p:prior=p
        elif node.tag==qn("w:tbl"):
            if prior.startswith(caption_prefix):matches.append((prior,Table(node,doc)))
            prior=""
    if len(matches)!=1:raise ValueError("caption must identify exactly one table")
    caption,t=matches[0]
    if len(t.rows)>250 or len(t.columns)>60 or len(t.rows)<2:raise ValueError("table size bounds")
    # row.cells resolves gridSpan and vMerge using native OOXML; genuine blank stays blank.
    grid=[]
    for r in t.rows:
        if r.grid_cols_before or r.grid_cols_after or len(r.cells)!=len(t.columns):raise ValueError("omitted grid cells unsupported")
        if any(c.tables for c in r.cells):raise ValueError("nested tables unsupported")
        grid.append([clean(c.text) for c in r.cells])
    header=grid[0]
    if any(header.count(c)!=1 for c in columns):raise ValueError("requested header missing or ambiguous")
    indexes=[header.index(c) for c in columns]
    rows=[[r[i] for i in indexes] for r in grid]
    if any(len(c)>2000 for r in rows for c in r):raise ValueError("cell text bound")
    b=io.StringIO(newline="");csv.writer(b,lineterminator="\n").writerows(rows)
    output=b.getvalue().encode()
    if len(output)>100_000:raise ValueError("projection output too large")
    return output,{"caption":caption,"source_sha256":hashlib.sha256(raw).hexdigest(),"source_rows":len(grid)-1,"projected_rows":len(rows),"fields":len(rows)*len(columns),"columns":columns}
