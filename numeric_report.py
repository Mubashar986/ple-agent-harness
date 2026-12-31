"""Deterministic, scoped descriptive-statistics PDF renderer."""
from __future__ import annotations
import csv, io, hashlib, re, math
from decimal import Decimal, InvalidOperation, localcontext

MAX_REPORT_ROWS=50000
MAX_REPORT_COLUMNS=6
MAX_REPORT_SOURCE=1_000_000

def compute_stats(raw,columns):
    if len(raw)>MAX_REPORT_SOURCE:
        raise ValueError("report source exceeds size limit")
    if type(columns) is not list or not 1<=len(columns)<=MAX_REPORT_COLUMNS or any(type(x) is not str or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,35}",x) for x in columns) or len(set(columns))!=len(columns):
        raise ValueError("invalid numeric report columns")
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    headers=reader.fieldnames or []
    if len(set(headers))!=len(headers) or any(c not in headers for c in columns):
        raise ValueError("missing or ambiguous numeric columns")
    values={c:[] for c in columns}
    for i,row in enumerate(reader):
        if i>=MAX_REPORT_ROWS or None in row or any(v is None for v in row.values()):
            raise ValueError("report row bounds or malformed CSV")
        for c in columns:
            try:v=Decimal(row[c])
            except (InvalidOperation,TypeError):raise ValueError("nonnumeric report cell")
            if not v.is_finite() or abs(v)>Decimal("1e12") or len(v.as_tuple().digits)>40:
                raise ValueError("number outside finite numeric report bounds")
            values[c].append(v)
    with localcontext() as ctx:
        ctx.prec=60
        stats=[]
        for c,arr in values.items():
            n=len(arr)
            if n<2:raise ValueError("sample SD requires at least two rows")
            mean=sum(arr)/n
            sd=(sum((x-mean)**2 for x in arr)/(n-1)).sqrt()
            def fmt(x):return format(x.quantize(Decimal("0.000001")),"f")
            stats.append({"column":c,"count":n,"mean":fmt(mean),"min":fmt(min(arr)),"max":fmt(max(arr)),"sample_sd":fmt(sd)})
    return stats

def render_numeric_pdf(raw,columns,source_name,source_url):
    # Imported lazily so ordinary non-PDF tools do not load renderer.
    from reportlab.pdfgen import canvas
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    if not re.fullmatch(r"https://[A-Za-z0-9./_?&=%+-]{1,180}",source_url):
        raise ValueError("invalid source URL")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,90}",source_name):
        raise ValueError("invalid source filename")
    stats=compute_stats(raw,columns)
    digest=hashlib.sha256(raw).hexdigest()
    buf=io.BytesIO(); c=canvas.Canvas(buf,pagesize=A4,invariant=1,pageCompression=1)
    c.setTitle("Descriptive measurement report")
    c.setAuthor("PLE Evidence Harness")
    w,h=A4
    c.setFillColor(colors.HexColor("#172b45"));c.rect(0,h-130,w,130,fill=1,stroke=0)
    c.setFillColor(colors.white);c.setFont("Helvetica-Bold",22);c.drawString(40,h-54,"Descriptive measurement report")
    c.setFont("Helvetica",11);c.drawString(40,h-78,"Actual recorded measurements | No prediction or design certification")
    c.setFillColor(colors.HexColor("#bce5d9"));c.setFont("Helvetica-Bold",14);c.drawString(40,h-107,f"{stats[0]['count']:,} observations   /   {len(columns)} numeric variables")
    c.setFillColor(colors.HexColor("#172b45"));c.setFont("Helvetica-Bold",14);c.drawString(40,h-167,"Source and provenance")
    c.setFont("Helvetica",10);c.drawString(40,h-188,"Input: "+source_name)
    c.drawString(40,h-205,"Reference: "+source_url)
    c.setFont("Courier",8);c.drawString(40,h-222,"SHA-256: "+digest)
    c.setFont("Helvetica-Bold",14);c.drawString(40,h-262,"Measured summary")
    y=h-288
    c.setFillColor(colors.HexColor("#e6eef6"));c.rect(40,y-8,w-80,26,fill=1,stroke=0)
    c.setFillColor(colors.HexColor("#172b45"));c.setFont("Helvetica-Bold",9)
    c.drawString(48,y,"VARIABLE")
    for x,label in zip([190,280,365,447,545],["COUNT","MEAN","MIN","MAX","SAMPLE SD"]):c.drawRightString(x,y,label)
    y-=31
    for i,s in enumerate(stats):
        if i%2==0:
            c.setFillColor(colors.HexColor("#f5f7fa"));c.rect(40,y-7,w-80,24,fill=1,stroke=0)
        c.setFillColor(colors.HexColor("#172b45"));c.setFont("Helvetica",9)
        if c.stringWidth(s["column"],"Helvetica",9)>130:raise ValueError("column label too wide")
        c.drawString(48,y,s["column"])
        for x,key in zip([190,280,365,447,545],["count","mean","min","max","sample_sd"]):
            val=str(s[key])
            if c.stringWidth(val,"Helvetica",9)>82:raise ValueError("numeric value too wide")
            c.drawRightString(x,y,val)
        y-=30
    y-=12
    c.setFillColor(colors.HexColor("#172b45"));c.setFont("Helvetica-Bold",12);c.drawString(40,y,"Method and limitations")
    c.setFont("Helvetica",10)
    for line in ["All listed observations counted once in source order; no missing-value imputation.",
                 "Sample standard deviation divides by n-1; numeric results rounded to six decimals.",
                 "Descriptive only. These measurements do not establish a causal relationship,",
                 "predictive model, structural design suitability, or safety certification."]:
        y-=18;c.drawString(40,y,line)
    c.setStrokeColor(colors.HexColor("#a6b4c5"));c.line(40,62,w-40,62)
    c.setFont("Helvetica",9);c.drawString(40,44,"Verified artifact tool | Source-bound report")
    c.drawRightString(w-40,44,"1 / 1")
    c.showPage();c.save()
    payload=buf.getvalue()
    if len(payload)>MAX_REPORT_SOURCE:raise ValueError("PDF output too large")
    return payload,stats,digest

def inspect_numeric_pdf(raw,stats,digest):
    from pypdf import PdfReader
    r=PdfReader(io.BytesIO(raw),strict=True)
    if len(r.pages)!=1:raise ValueError("unexpected PDF page count")
    text=r.pages[0].extract_text() or ""
    required=["Descriptive measurement report",digest,"Descriptive only"]
    for s in stats:
        required.extend(str(s[k]) for k in ["column","count","mean","min","max","sample_sd"])
    if not all(s in text for s in required):raise ValueError("PDF extracted text missing expected fields")
    return len(required)
