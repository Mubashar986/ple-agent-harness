"""Independent fixed-index XML and XLSX source oracle for actual ECUK 2020 P2."""
from zipfile import ZipFile
from xml.etree import ElementTree as E
from pathlib import Path
import hashlib,math,sys
import openpyxl
T='{urn:oasis:names:tc:opendocument:xmlns:table:1.0}'
O='{urn:oasis:names:tc:opendocument:xmlns:office:1.0}'
GROUPS=['Solid Fuel','Petroleum','Gas','Bioenergy and waste','Electricity','Total']
HEADERS=['Year']+[f'{g} / Total (ktoe)' for g in GROUPS]
def sparse(row):
    out={};j=0
    for c in row:
        n=int(c.get(T+'number-columns-repeated','1'))
        v=c.get(O+'value') or ''.join(c.itertext()).strip()
        if v:
            assert n==1 and j<40
            out[j]=v
        j+=n
    return out
def source(ods,xlsx,first=2010,last=2019):
    assert hashlib.sha256(ods.read_bytes()).hexdigest()=="e9cfe5142f981774c4a9308c122ea5b9754b92b13bc9233eb8d8a8225cbd9881"
    assert hashlib.sha256(xlsx.read_bytes()).hexdigest()=="e1036b1cfc43ff596c9b647dcc5468b543f641827a9332adcbd7472edcb5dc91"
    with ZipFile(ods) as z:root=E.fromstring(z.read('content.xml'))
    tabs=[t for t in root.findall('.//'+T+'table') if t.get(T+'name')=='Table_P2'];assert len(tabs)==1
    rows=tabs[0].findall(T+'table-row');assert len(rows)==64
    w=openpyxl.load_workbook(xlsx,data_only=True)['Table P2']
    indices=[0,5,11,17,23,29,35];keys=[0]+[c for c in range(1,36) if c%6!=0]
    assert sparse(rows[0])=={0:'Consumption by fuel and sector 1970 to 2019'}
    assert sparse(rows[1])=={0:'Thousand tonnes of oil equivalent'}
    a,b=sparse(rows[2]),sparse(rows[3])
    assert [a[p] for p in [1,7,13,19,25,31]]==GROUPS
    assert all(b[i]=='Total' for i in indices[1:])
    assert [w.cell(5,j+1).value for j in [1,7,13,19,25,31]]==GROUPS[:4]+['Electricity3','Total']
    assert all(w.cell(6,j+1).value=='Total' for j in indices[1:])
    allvals=[];checks=0
    for i in range(50):
        v=sparse(rows[4+i]);assert v[0]==str(1970+i)
        for j in keys:
            assert math.isclose(float(v[j]),w.cell(7+i,j+1).value,rel_tol=1e-12,abs_tol=1e-8),(i,j)
            checks+=1
        line=[v[j] for j in indices]
        assert math.isclose(sum(map(float,line[1:6])),float(line[6]),rel_tol=1e-10,abs_tol=1e-6)
        allvals.append(line)
    assert checks==1550 and len(allvals)==50 and 1970<=first<=last<=2019
    expected=[HEADERS]+allvals[first-1970:last-1969]
    view='ECUK 2020, Table_P2, Consumption by fuel and sector; actual native values in ktoe. Each group has Industry, Transport, Domestic, Services, Total. Selected Total subcolumn per explicit group.\n'+'\n'.join(' | '.join(v) for v in expected)+'\n'
    return view,expected,checks
if __name__=='__main__':
    ods,xlsx,dest=map(Path,sys.argv[1:]);view,expected,checks=source(ods,xlsx)
    dest.write_text(view)
    print(f"{checks} numeric cross-format cells; 50 actual subtotal agreement checks; source view SHA {hashlib.sha256(dest.read_bytes()).hexdigest()}")
