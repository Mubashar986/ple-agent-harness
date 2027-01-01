"""Native editable descriptive memo; bytes and content inspected before receipt."""
from __future__ import annotations
import hashlib, io, re, zipfile
from datetime import datetime, timezone
from xml.etree import ElementTree as ET
from numeric_report import compute_stats, MAX_REPORT_SOURCE

FIELDS=("column","count","mean","min","max","sample_sd")
HEADER=("Variable (unit in name)","Count","Mean","Min","Max","Sample SD")
NS={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}

def inspect_numeric_docx(raw,stats,digest,source_name,source_url):
    if len(raw)>MAX_REPORT_SOURCE:raise ValueError("DOCX size limit")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if z.testzip() or len(set(z.namelist()))!=len(z.namelist()):raise ValueError("invalid DOCX ZIP")
        root=ET.fromstring(z.read("word/document.xml"))
        if "word/vbaProject.bin" in z.namelist():raise ValueError("unexpected macro")
        if root.find(".//w:drawing",NS) is not None:raise ValueError("expected editable text/table")
        tables=root.findall(".//w:tbl",NS)
        if len(tables)!=1:raise ValueError("expected one native table")
        def contents(node):return "".join(t.text or "" for t in node.findall(".//w:t",NS))
        rows=[[contents(c) for c in row.findall("w:tc",NS)] for row in tables[0].findall("w:tr",NS)]
        expected=[list(HEADER)]+[[str(s[f]) for f in FIELDS] for s in stats]
        if rows!=expected:raise ValueError("DOCX table mismatch")
        text=contents(root)
        if not all(x in text for x in (digest,source_name,source_url,"Descriptive only","n-1","six decimal places")):raise ValueError("missing provenance or method")
    return sum(len(row) for row in expected)+5

def render_numeric_docx(raw,columns,source_name,source_url):
    from docx import Document
    from docx.shared import Inches,Pt,RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    if not re.fullmatch(r"https://[A-Za-z0-9./_?&=%+-]{1,180}",source_url):raise ValueError("invalid source URL")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,90}",source_name):raise ValueError("invalid source filename")
    stats=compute_stats(raw,columns);digest=hashlib.sha256(raw).hexdigest()
    d=Document();section=d.sections[0]
    section.page_width=Inches(8.5);section.page_height=Inches(11)
    section.left_margin=section.right_margin=section.top_margin=section.bottom_margin=Inches(1)
    for name in ("Normal","Title","Heading 1"):
        s=d.styles[name];s.font.name="Times New Roman";s.font.size=Pt({"Normal":12,"Title":18,"Heading 1":15}[name]);s.font.color.rgb=RGBColor(0,0,0)
        s.paragraph_format.space_after=Pt(6);s.paragraph_format.line_spacing=1.1
        fonts=s.element.xpath("./w:rPr/w:rFonts")
        for f in fonts:
            for attr in ("asciiTheme","hAnsiTheme","eastAsiaTheme","cstheme","csTheme"):
                f.attrib.pop(qn("w:"+attr),None)
            for attr in ("ascii","hAnsi","eastAsia","cs"):f.set(qn("w:"+attr),"Times New Roman")
        for border in s.element.xpath("./w:pPr/w:pBdr/w:bottom"):border.set(qn("w:val"),"nil")
    d.core_properties.title="Historical measurement memo"
    d.core_properties.author="PLE Evidence Harness"
    d.core_properties.created=d.core_properties.modified=datetime(2000,1,1,tzinfo=timezone.utc)
    d.add_heading("Historical measurement memo",0)
    d.add_paragraph(f"Summary of {stats[0]['count']:,} recorded observations for {len(columns)} measured variables. Descriptive only; not a forecast, operating recommendation, or design certification.")
    d.add_heading("Source and provenance",1)
    d.add_paragraph("Input: "+source_name)
    d.add_paragraph("Reference: "+source_url)
    p=d.add_paragraph("SHA-256: "+digest);p.runs[0].font.size=Pt(10)
    d.add_heading("Recorded measurements",1)
    t=d.add_table(rows=0,cols=6);t.style="Table Grid";t.autofit=False
    widths=(1.67,0.65,1.05,1.05,1.03,1.05)
    for c,w in zip(t.columns,widths):c.width=Inches(w)
    for idx,values in enumerate([HEADER]+[[str(s[f]) for f in FIELDS] for s in stats]):
        cells=t.add_row().cells
        for j,(c,v,w) in enumerate(zip(cells,values,widths)):
            c.width=Inches(w);c.text=v
            p=c.paragraphs[0];p.paragraph_format.space_after=Pt(4)
            if j:p.alignment=WD_ALIGN_PARAGRAPH.RIGHT
            for r in p.runs:r.font.name="Times New Roman";r.font.size=Pt(10);r.bold=idx==0
            if idx==0:
                from docx.oxml import OxmlElement
                shade=OxmlElement("w:shd");shade.set(qn("w:fill"),"E6EEF6");c._tc.get_or_add_tcPr().append(shade)
    d.add_heading("Method and limits",1)
    d.add_paragraph("Each recorded row is counted once. No imputation. Sample standard deviation divides by n-1; calculated values are rounded to six decimal places. This table describes the supplied measurements only and does not establish causation or validate a design.")
    buf=io.BytesIO();d.save(buf)
    # Normalize package timestamps for stable repeat rendering; preserve OOXML members.
    out=io.BytesIO()
    with zipfile.ZipFile(buf) as src,zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED) as dst:
        for name in sorted(src.namelist()):
            info=zipfile.ZipInfo(name,date_time=(2000,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;dst.writestr(info,src.read(name))
    payload=out.getvalue()
    inspect_numeric_docx(payload,stats,digest,source_name,source_url)
    return payload,stats,digest
