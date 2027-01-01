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
    assert hashlib.sha256(odt.read_bytes()).hexdigest()=='4b1247d0f689f5fc7ea67f9f8e71bf19a668f40ca408d1845e12a0b2ca57e236'
    assert hashlib.sha256(pdf.read_bytes()).hexdigest()=='1c28fd4c3b0aa2e23791c9843b008609b216cd0ac32b1d94db7ccafa54c1a40a'
    root=E.fromstring(zipfile.ZipFile(odt).read('content.xml'))
    rows=root.findall('.//'+T+'table')[15].findall(T+'table-row')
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
        physical.append([vals[i] for i in [0,1,8,13,14]])
        expected.append([v]+[vals[i] for i in [1,8,13,14]])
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
            if len(nums)==13:lines.append([nums[i] for i in [6,11,12]])
        if len(lines)==12:found.append(lines)
    assert len(found)==1, len(found)
    assert found[0]==[r[2:] for r in expected[1:]]
    view='Planning Inspectorate, 22 July 2021, Table 6 — time to decision by procedure (Jul 20 to Jun 21).\nPhysical cells, source order. [MERGE_FROM_ABOVE] means explicitly covered vertical cell; [EMPTY] means ordinary blank. Delimiter |. Retain printed revision flags.\n'+'\n'.join(' | '.join(r) for r in physical)+'\n'
    return view,expected
if __name__=='__main__':
    odt,pdf,dest=map(Path,sys.argv[1:])
    view,expected=source(odt,pdf)
    dest.write_text(view)
    print(len(view.encode()),hashlib.sha256(view.encode()).hexdigest(), '36 PDF cells verified')
