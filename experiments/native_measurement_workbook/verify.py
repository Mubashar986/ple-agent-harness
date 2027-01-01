"""Independent source XML, spreadsheet formula/cache and archive verifier."""
import csv, io, json, math, statistics, sys, zipfile, xml.etree.ElementTree as E
from pathlib import Path
from collections import defaultdict
import openpyxl
def oracle(source):
    ns={"m":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(source) as z:
        strings=["".join(x.itertext()) for x in E.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si",ns)]
        rows=[]
        for row in E.fromstring(z.read("xl/worksheets/sheet1.xml")).findall(".//m:row",ns):
            i=int(row.attrib["r"])
            if i<3:continue
            c=row.findall("m:c",ns)
            assert [x.attrib["r"] for x in c]==[f"A{i}",f"B{i}"]
            rows.append((i,strings[int(c[0].find("m:v",ns).text)],float(c[1].find("m:v",ns).text)))
    return rows
def verify(source,root):
    raw=oracle(source);groups=defaultdict(list)
    for _,g,v in raw:groups[g].append(v)
    expected=[]
    for g,vs in sorted(groups.items()):
        mean=sum(vs)/len(vs);sd=math.sqrt(sum((x-mean)**2 for x in vs)/(len(vs)-1))
        expected.append([g,len(vs),mean,sd,min(vs),max(vs)])
    p=root/"measurements.xlsx";a=openpyxl.load_workbook(p,data_only=True);b=openpyxl.load_workbook(p,data_only=False)
    records=list(a["Measurements"].values)[1:];assert records==sorted(raw,key=lambda r:r[1])
    assert list(a["Summary"].values)[3][:6]==("Machine","Count","Mean (J)","Sample SD (J)","Minimum (J)","Maximum (J)")
    start=2;formulas=0;cache=0
    for r,(g,count,*vs) in enumerate(expected,5):
        s=a["Summary"];assert s.cell(r,1).value==g
        for col,(fn,val) in enumerate(zip(("COUNT","AVERAGE","STDEV","MIN","MAX"),[count,*vs]),2):
            assert b["Summary"].cell(r,col).value==f"={fn}(Measurements!C{start}:C{start+count-1})";formulas+=1
            assert math.isclose(s.cell(r,col).value,val,rel_tol=1e-12,abs_tol=1e-12);cache+=1
        start+=count
    c=list(csv.reader((root/"summary.csv").open()));assert len(c)==len(expected)+1
    assert c[0]==["Machine","Count","Mean (J)","Sample SD (J)","Minimum (J)","Maximum (J)"]
    for row,(g,count,*vs) in zip(c[1:],expected):assert row==[g,str(count),*[f"{x:.6f}" for x in vs]]
    with zipfile.ZipFile(p) as z:
        ns={"c":"http://schemas.openxmlformats.org/drawingml/2006/chart"}
        chart=E.fromstring(z.read("xl/charts/chart1.xml"));refs=[n.text.replace("'","") for n in chart.findall(".//c:f",ns)]
        assert f"Summary!$A$5:$A${4+len(expected)}" in refs and f"Summary!$C$5:$C${4+len(expected)}" in refs,refs
        categories=[x.find("c:v",ns).text for x in chart.findall(".//c:strCache/c:pt",ns)]
        values=[float(x.find("c:v",ns).text) for x in chart.findall(".//c:numCache/c:pt",ns)]
        assert categories==[r[0] for r in expected]
        assert len(values)==len(expected) and all(math.isclose(x,r[2],rel_tol=1e-12,abs_tol=1e-12) for x,r in zip(values,expected))
    with zipfile.ZipFile(root/"measurement-results.zip") as z:
        assert sorted(z.namelist())==["measurements.xlsx","summary.csv"] and z.testzip() is None
        assert all(z.read(n)==(root/n).read_bytes() for n in z.namelist())
    return {"complete":True,"source_rows":len(raw),"source_cells":len(raw)*2,"groups":len(expected),"formula_cells":formulas,"cached_values":cache,"csv_cells":len(c)*len(c[0]),"chart_ranges":2,"chart_cache_points":2*len(expected),"archive_exact":True,"stats":expected}
if __name__=="__main__":print(json.dumps(verify(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
