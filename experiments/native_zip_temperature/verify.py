"""Separate oracle: position-based original CSV and integer milliKelvin residual arithmetic."""
import csv,io,zipfile,sys,json,hashlib
from pathlib import Path
from collections import defaultdict
def oracle(path):
    with zipfile.ZipFile(path) as z:
        b=z.read("LNE_NIST_InterlabData2016.csv")
    assert hashlib.sha256(b).hexdigest()=="41c0aa5d168106273e64fda6ee6bc384d5cbda5b2b01f8e885238919dc290425"
    it=csv.reader(io.StringIO(b.decode("utf-8-sig")));header=next(it)
    assert header[6:9]==["Th","Tc","Tm"]
    groups=defaultdict(list)
    for row in it:
        assert len(row)==11
        h,c,m=[int(row[i].replace(".","")) for i in [6,7,8]]
        groups[tuple(int(x) for x in row[:3])].append(abs(2*m-h-c)*5)
    assert sum(map(len,groups.values()))==148
    return groups
def expected(path,round_number,materials):
    g=oracle(path)
    rows=[["Round","Material","Lab","Count","NonzeroDifferenceCount","MaxAbsDifference_K"]]
    for key,vals in sorted(g.items()):
        if key[0]==round_number and key[1] in materials:
            mx=max(vals);rows.append([*map(str,key),str(len(vals)),str(sum(x!=0 for x in vals)),f"{mx//1000}.{mx%1000:03}"])
    return rows
def verify(path,root):
    expect=expected(path,1,[1,2]);output=root/"consistency.csv";actual=list(csv.reader(output.open())) if output.exists() else []
    n=sum(1 for i,row in enumerate(expect) for j,x in enumerate(row) if i<len(actual) and j<len(actual[i]) and actual[i][j]==x)
    shape=len(actual)==len(expect) and all(len(r)==len(expect[0]) for r in actual)
    arc=False
    try:
        with zipfile.ZipFile(root/"consistency-results.zip") as z:
            arc=z.namelist()==["consistency.csv"] and z.testzip() is None and z.read("consistency.csv")==output.read_bytes()
    except (OSError,zipfile.BadZipFile,KeyError):pass
    return {"exact_cells":n,"total_cells":sum(map(len,expect)),"shape":shape,"archive_exact":arc,"source_rows":148,"selected_rows":sum(int(r[3]) for r in expect[1:]),"expected_groups":len(expect)-1,"complete":bool(n==sum(map(len,expect)) and shape and arc)}
if __name__=="__main__":
    r=verify(Path(sys.argv[1]),Path(sys.argv[2]));print(json.dumps(r));sys.exit(0 if r["complete"] else 1)
