"""Independent oracle for the actual September 2026 primary-energy workbooks.
Fixed source indices validated against two original metadata/header records.
Does not import production parser.
"""
import csv,hashlib,math,sys,zipfile
from pathlib import Path
from xml.etree import ElementTree as E
import openpyxl
T='{urn:oasis:names:tc:opendocument:xmlns:table:1.0}'
O='{urn:oasis:names:tc:opendocument:xmlns:office:1.0}'
C1=['Year','Primary consumption - unadjusted (ktoe)','Primary consumption - temperature corrected (ktoe)','Mean air temperatures (degree Celsius)']
C2=['Year','Primary consumption - unadjusted (ktoe)','Final consumption (ktoe)','Primary/final ratio']
COLS=C1+C2[2:]
def source(ods,xlsx,first=2016,last=2025):
    assert hashlib.sha256(ods.read_bytes()).hexdigest()=="a189e006488eda830101d685db15c3e1a001befcd82ad34d05daca417df07977"
    assert hashlib.sha256(xlsx.read_bytes()).hexdigest()=="44444ea7e84873a0b65471e7ed5181cfc0746e5d0fd064a2f4cb2769d73a8446"
    with zipfile.ZipFile(ods) as z: root=E.fromstring(z.read('content.xml'))
    w=openpyxl.load_workbook(xlsx,data_only=True); datasets=[];checks=0
    for name,header in [('Table_P1',C1),('Table_P2',C2)]:
        tab=[t for t in root.findall('.//'+T+'table') if t.get(T+'name')==name];assert len(tab)==1
        rows=tab[0].findall(T+'table-row');assert len(rows)==60
        assert [''.join(c.itertext()) for c in list(rows[2])[:4]]==header
        assert [w[name.replace('_',' ')].cell(3,j+1).value for j in range(4)]==header
        data=[]
        for i,row in enumerate(rows[3:59],3):
            cells=list(row);assert len(cells)==5
            assert cells[4].get(T+'number-columns-repeated')=='16380' and not cells[4].get(O+'value-type')
            values=[c.attrib[O+'value'] for c in cells[:4]]
            assert values[0]==str(1970+i-3)
            for j,v in enumerate(values):
                assert math.isclose(float(v),w[name.replace('_',' ')].cell(i+1,j+1).value,rel_tol=1e-12,abs_tol=1e-9)
                checks+=1
            data.append(values)
        assert rows[59].get(T+'number-rows-repeated')=='1048517'
        assert len(rows[59])==1 and rows[59][0].get(T+'number-columns-repeated')=='16384' and not rows[59][0].get(O+'value-type')
        datasets.append(data)
    a,b=datasets
    assert len(a)==len(b)==56 and checks==448 and all(x[:2]==y[:2] for x,y in zip(a,b))
    assert 1970<=first<=last<=2025
    sel=slice(first-1970,last-1969)
    view='Energy Consumption in the UK 2026, DESNZ 24 September 2026. Native unrounded office:value strings; not displayed rounding.\n'+'Table_P1\n'+'\n'.join(' | '.join(r) for r in [C1]+a[sel])+'\nTable_P2\n'+'\n'.join(' | '.join(r) for r in [C2]+b[sel])+'\n'
    expected=[COLS]+[x+y[2:] for x,y in zip(a[sel],b[sel])]
    return view,expected,checks
if __name__=='__main__':
    ods,xlsx,view=map(Path,sys.argv[1:])
    text,expected,checks=source(ods,xlsx)
    view.write_text(text)
    print(f"{checks} numeric ODS/XLSX checks; {len(expected)} rows, {len(expected[0])} columns; source view SHA {hashlib.sha256(view.read_bytes()).hexdigest()}")
