"""Opt-in descriptive statistics for actual historical numeric workbooks; no conformity claims."""
from __future__ import annotations
import csv, io, math, statistics, zipfile
from collections import defaultdict
from datetime import datetime, timezone
def build_measurement(raw:bytes,sheet:str,source_url:str):
    import openpyxl, xlsxwriter
    if len(raw)>1_000_000: raise ValueError("input too large")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if len(z.infolist())>100 or sum(i.file_size for i in z.infolist())>8_000_000: raise ValueError("archive bounds")
        if any(i.filename.startswith("xl/externalLinks/") or "vbaProject" in i.filename for i in z.infolist()): raise ValueError("external or macro content")
    w=openpyxl.load_workbook(io.BytesIO(raw),read_only=True,data_only=False,keep_links=False)
    try:
        if sheet not in w.sheetnames: raise ValueError("sheet")
        s=w[sheet]
        if s.max_row>2500 or s.max_column!=2: raise ValueError("unsupported shape")
        it=iter(s.values); title=next(it); header=next(it)
        if header!=("Machine","Energy (J)"): raise ValueError("exact header")
        groups=defaultdict(list); records=[]
        for i,(g,v) in enumerate(it,3):
            if type(g) is not str or not g.isascii() or not g.isalnum() or len(g)>12 or type(v) not in (float,int) or not math.isfinite(v):
                raise ValueError("invalid source row")
            records.append((i,g,v));groups[g].append(v)
        if not 1<=len(groups)<=12 or any(len(v)<2 for v in groups.values()): raise ValueError("group bounds")
    finally:w.close()
    # A contiguous prepared copy makes each group's formula reference inspectable.
    ordered=sorted(records,key=lambda r:r[1]); summary=[]
    o=io.BytesIO(); book=xlsxwriter.Workbook(o,{"in_memory":True,"strings_to_formulas":False,"strings_to_urls":False})
    book.set_properties({"title":"Historical measurement summary","author":"Research prototype","created":datetime(2024,7,24,tzinfo=timezone.utc)})
    sh=book.add_worksheet("Summary"); data=book.add_worksheet("Measurements")
    h=book.add_format({"bold":True,"bg_color":"#16334B","font_color":"white","text_wrap":True})
    n=book.add_format({"num_format":"0.000000","font_color":"#111827"})
    inp=book.add_format({"num_format":"0.00","font_color":"#176B80"})
    sh.set_column("A:A",20);sh.set_column("B:F",18);sh.set_column("G:G",3);sh.set_column("H:O",12)
    sh.merge_range("A1:F1","Historical energy measurements (descriptive only)",book.add_format({"bold":True,"font_size":16,"font_color":"#16334B"}))
    sh.merge_range("A2:F2","Not certification, conformity assessment or expanded uncertainty.")
    sh.write_row("A4",["Machine","Count","Mean (J)","Sample SD (J)","Minimum (J)","Maximum (J)"],h)
    data.set_column("A:A",14);data.set_column("B:B",14);data.set_column("C:C",16)
    data.write_row("A1",["Original row","Machine","Energy (J)"],h)
    for j,(i,g,v) in enumerate(ordered,1):data.write_row(j,0,[i,g]);data.write_number(j,2,v,inp)
    data.freeze_panes(1,0);data.autofilter(0,0,len(ordered),2);sh.freeze_panes(4,1)
    offset=2
    for j,(g,vs) in enumerate(sorted(groups.items()),4):
        end=offset+len(vs)-1; rng=f"Measurements!C{offset}:C{end}"
        stats=[len(vs),statistics.mean(vs),statistics.stdev(vs),min(vs),max(vs)]
        sh.write(j,0,g)
        for col,(fn,val) in enumerate(zip(("COUNT","AVERAGE","STDEV","MIN","MAX"),stats),1):
            sh.write_formula(j,col,f"={fn}({rng})",None if col==1 else n,val)
        summary.append([g,*stats]);offset=end+1
    end=4+len(summary)
    chart=book.add_chart({"type":"column"})
    chart.add_series({"name":"Mean recorded energy (J)","categories":["Summary",4,0,end-1,0],"values":["Summary",4,2,end-1,2],"fill":{"color":"#176B80"}})
    chart.set_title({"name":"Recorded means by source label"});chart.set_y_axis({"name":"Mean energy (J)","min":0});chart.set_legend({"none":True});sh.insert_chart("H4",chart)
    sh.write(end+2,0,"Source:");sh.write_url(end+2,1,source_url,string="Original NIST public dataset")
    sh.write(end+3,0,"Source rows");sh.write_number(end+3,1,len(records))
    sh.merge_range(end+5,0,end+5,5,"Grouped source rows retain original row numbers. SD is sample variability, not uncertainty.")
    book.close()
    f=io.StringIO(newline="");writer=csv.writer(f,lineterminator="\n");writer.writerow(["Machine","Count","Mean (J)","Sample SD (J)","Minimum (J)","Maximum (J)"])
    for g,count,*vals in summary:writer.writerow([g,count,*[f"{x:.6f}" for x in vals]])
    return o.getvalue(),f.getvalue().encode(),{"source_rows":len(records),"groups":len(summary),"formula_cells":5*len(summary)}
