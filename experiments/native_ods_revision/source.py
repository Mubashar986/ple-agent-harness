"""Independent fixed-index primary P1 audit using the separate released XLSX."""
from pathlib import Path
import hashlib,math,zipfile
from decimal import Decimal,localcontext
from xml.etree import ElementTree as E
import openpyxl
T='{urn:oasis:names:tc:opendocument:xmlns:table:1.0}'
O='{urn:oasis:names:tc:opendocument:xmlns:office:1.0}'
X='{urn:oasis:names:tc:opendocument:xmlns:text:1.0}'
HEADERS=[["Year","Unadjusted thousand tonnes of oil equivalent (ktoe)","Temperature corrected thousand tonnes of oil equivalent (ktoe)","Mean air temperatures (degree Celsius)"],["Year","Primary consumption - unadjusted (ktoe)","Primary consumption - temperature corrected (ktoe)","Mean air temperatures (degree Celsius)"]]
OUT=["Year","old_unadjusted","new_unadjusted","delta_unadjusted","old_corrected","new_corrected","delta_corrected"]
ODSHA=["8c9cc82cd974ce87da8327b8bfaa759cd3de14baee0254995e025ba984652c29","a189e006488eda830101d685db15c3e1a001befcd82ad34d05daca417df07977"]
XLSHA=["c6a3e32a94f52c507df42111c204c145555e30d2d802c68879ed4382a3c956b9","44444ea7e84873a0b65471e7ed5181cfc0746e5d0fd064a2f4cb2769d73a8446"]
def source(ods_a,ods_b,xlsx_a,xlsx_b,first=1990,last=1999):
    data=[];checks=0
    for n,(ods,xlsx) in enumerate(zip((ods_a,ods_b),(xlsx_a,xlsx_b))):
        assert hashlib.sha256(ods.read_bytes()).hexdigest()==ODSHA[n]
        assert hashlib.sha256(xlsx.read_bytes()).hexdigest()==XLSHA[n]
        with zipfile.ZipFile(ods) as z:r=E.fromstring(z.read('content.xml'))
        tab=[t for t in r.findall('.//'+T+'table') if t.get(T+'name')=='Table_P1'];assert len(tab)==1
        rows=tab[0].findall(T+'table-row');assert len(rows)==59+n
        w=openpyxl.load_workbook(xlsx,data_only=True)['Table P1']
        assert [' '.join(' '.join(p.text or '' for p in c if p.tag==X+'p').split()) for c in list(rows[2])[:4]]==HEADERS[n]
        assert [' '.join(w.cell(3,j).value.split()) for j in range(1,5)]==HEADERS[n]
        vals={}
        for i,row in enumerate(rows[3:-1],4):
            v=[c.attrib[O+'value'] for c in list(row)[:4]]
            for j,x in enumerate(v,1):
                assert math.isclose(float(x),w.cell(i,j).value,rel_tol=1e-12,abs_tol=1e-8)
                checks+=1
            assert int(v[0])==1970+i-4
            vals[int(v[0])]=v
        data.append(vals)
    a,b=data;assert checks==444 and len(a)==55 and len(b)==56 and len(set(a)&set(b))==55
    years=range(first,last+1)
    def d(x,y):
        with localcontext() as ctx:
            ctx.prec=300
            v=Decimal(x)-Decimal(y)
        if not v:return '0'
        return format(v.normalize(),'f')
    expected=[OUT]+[[str(y),a[y][1],b[y][1],d(b[y][1],a[y][1]),a[y][2],b[y][2],d(b[y][2],a[y][2])] for y in years]
    view='Exact cached ODS strings from Table_P1, older 2025/newer 2026 release. Same historical year; not a temporal consumption change.\n'
    for n,ds in enumerate((a,b)):
        view+=str(2025+n)+' edition\n'+' | '.join(HEADERS[n])+'\n'+'\n'.join(' | '.join(ds[y]) for y in years)+'\n'
    return view,expected,checks
if __name__=='__main__':
    import sys
    a,b,x,y,out=map(Path,sys.argv[1:])
    view,expected,checks=source(a,b,x,y)
    out.write_text(view)
    print(checks,len(expected)*len(OUT),hashlib.sha256(out.read_bytes()).hexdigest())
