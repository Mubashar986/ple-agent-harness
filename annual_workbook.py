"""Bounded historical multi-file concentration audit, optional local XLSX builder."""
import csv,io,json,re,hashlib,subprocess,tempfile,zipfile
from pathlib import Path
from decimal import Decimal,InvalidOperation,localcontext

def aggregate_sources(sources,source_url):
    if not re.fullmatch(r"https://[A-Za-z0-9./_?&=%+-]{1,180}",source_url):raise ValueError("invalid source URL")
    if not 1<=len(sources)<=12 or sum(len(r) for _,r in sources)>8_000_000:raise ValueError("source size/count bounds")
    years=set();items=[];all_sums={c:Decimal(0) for c in ("CO","NOX")};n_total=0
    for name,raw in sorted(sources):
        m=re.fullmatch(r"emissions_(\d{4})\.csv",name)
        if not m or m[1] in years:raise ValueError("duplicate or invalid annual source filename")
        years.add(m[1]);year=int(m[1])
        read=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        if read.fieldnames!=["CO","NOX"]:raise ValueError("required projected columns")
        cols={c:[] for c in ("CO","NOX")}
        for row in read:
            if len(cols["CO"])>=100_000 or None in row or any(v is None for v in row.values()):raise ValueError("row bounds/shape")
            for c in cols:
                try:v=Decimal(row[c])
                except InvalidOperation:raise ValueError("invalid concentration")
                if not v.is_finite() or v<0 or v>1_000_000 or len(v.as_tuple().digits)>30:raise ValueError("invalid numeric bounds")
                cols[c].append(v)
        n=len(cols["CO"])
        if n<1:raise ValueError("empty annual file")
        item={"year":year,"source":name,"sha256":hashlib.sha256(raw).hexdigest(),"rows":n}
        for c,vals in cols.items():
            with localcontext() as ctx:
                ctx.prec=50;s=sum(vals);mean=s/n
            item[c]={"sum":str(s),"min":str(min(vals)),"max":str(max(vals)),"mean":str(mean)}
            all_sums[c]+=s
        n_total+=n;items.append(item)
    with localcontext() as ctx:
        ctx.prec=50
        pooled={c:{"row_weighted_mean":str(all_sums[c]/n_total),"unweighted_year_mean":str(sum(Decimal(x[c]["mean"]) for x in items)/len(items))} for c in all_sums}
    return {"source_url":source_url,"units":"mg/m3","partitions":items,"total_rows":n_total,"pooled":pooled,
            "method":"Recorded rows per annual file; weighted mean by count; no imputation. Concentration, not mass or operational advice."}

def render_annual_workbook(audit,node,script):
    """Only operator-configured fixed executable and reviewed builder, no model code."""
    if not Path(node).is_file() or not Path(script).is_file():raise ValueError("configured workbook builder unavailable")
    with tempfile.TemporaryDirectory(prefix="annual-report-") as td:
        p=Path(td);inp=p/"audit.json";out=p/"output.xlsx"
        inp.write_text(json.dumps(audit,sort_keys=True))
        r=subprocess.run([node,script,str(inp),str(out)],capture_output=True,timeout=90,check=False)
        if r.returncode!=0:raise ValueError("configured workbook builder failed")
        raw=out.read_bytes()
        if not 1<=len(raw)<=8_000_000:raise ValueError("workbook size")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            required={"[Content_Types].xml","xl/workbook.xml","xl/worksheets/sheet1.xml","xl/worksheets/sheet2.xml"}
            if not required<=set(z.namelist()) or z.testzip() is not None:raise ValueError("invalid workbook container")
            if any("vbaProject" in x or "externalLinks" in x for x in z.namelist()):raise ValueError("active/external workbook not allowed")
        return raw
