"""Actual ODT/PDF source projection and offline independent oracle."""
import csv,hashlib,json,re,subprocess,sys,zipfile
from pathlib import Path
from xml.etree import ElementTree as E
T='{urn:oasis:names:tc:opendocument:xmlns:table:1.0}'
X='{urn:oasis:names:tc:opendocument:xmlns:text:1.0}'
def celltext(e):
    def rec(n):
        if n.tag==X+'s':return ' '*int(n.get(X+'c','1'))
        if n.tag in (X+'line-break',X+'tab'):return ' '
        return (n.text or '')+''.join(rec(c)+(c.tail or '') for c in n)
    return ' '.join(' '.join(rec(p) for p in e.findall(X+'p')).split())
def source(odt,pdf):
    assert hashlib.sha256(odt.read_bytes()).hexdigest()=='4358fc6b809ccc20618f5048f829425cb1acb779e18042f7f50ba5d63f985d0e'
    assert hashlib.sha256(pdf.read_bytes()).hexdigest()=='0bdea0c7b3c43fb823bb81031822610e5179e28118a8a328c47707ee8215bac9'
    root=E.fromstring(zipfile.ZipFile(odt).read('content.xml'))
    rows=root.findall('.//'+T+'table')[16].findall(T+'table-row')
    physical=[]; expected=[]; remaining=0; anchor=None
    for row in rows:
        cells=list(row);assert len(cells)==15
        vals=[celltext(c) for c in cells]; c=cells[0]
        if c.tag==T+'covered-table-cell':
            assert remaining>0;remaining-=1
            v=anchor; vals[0]='[MERGE_FROM_ABOVE]'
        else:
            assert remaining==0
            v=vals[0]
            if not v:vals[0]='[EMPTY]'
            remaining=int(c.get(T+'number-rows-spanned','1'))-1;anchor=v
        physical.append([vals[i] for i in [0,1,7,12,14]])
        expected.append([v]+[vals[i] for i in [1,7,12,14]])
    assert remaining==0 and len(expected)==13
    text=subprocess.check_output(['pdftotext','-layout',str(pdf),'-'],text=True)
    # Capture table body after actual Table 6 heading, ignoring contents entries.
    candidates=re.split(r'Table 6[.: ]',text)
    found=[]
    for seg in candidates[1:]:
        seg=re.split(r'Table 7[.: ]',seg)[0]
        lines=[]
        for line in seg.splitlines():
            nums=re.findall(r'(?<![\w.])\d+\.\d+r?(?![\w.])',line)
            if len(nums)==13:lines.append([nums[i] for i in [5,10,12]])
        if len(lines)==12:found.append(lines)
    assert len(found)==1, len(found)
    assert found[0]==[r[2:] for r in expected[1:]]
    view='Planning Inspectorate, 19 August 2021, Table 6 — time to decision by procedure (Aug 20 to Jul 21).\nPhysical cells, source order. [MERGE_FROM_ABOVE] means explicitly covered vertical cell; [EMPTY] means ordinary blank. Delimiter |. Retain printed revision flags.\n'+'\n'.join(' | '.join(r) for r in physical)+'\n'
    assert [i for i,r in enumerate(physical) if r[0]=="[MERGE_FROM_ABOVE]"]==[2,3,6,7,8,10,11,12]
    assert [i for i,r in enumerate(physical) if r[0]=="[EMPTY]"]==[4]
    assert expected[0]==["Measure","Procedure","Jan 21","Jun 21","Total"]
    return view,expected
if __name__=='__main__':
    odt,pdf,dest=map(Path,sys.argv[1:])
    view,expected=source(odt,pdf)
    dest.write_text(view)
    print(len(view.encode()),hashlib.sha256(view.encode()).hexdigest(), '36 PDF cells verified')
