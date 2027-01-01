"""Bounded historical arithmetic-consistency report; not physical or conformity evaluation."""
import csv,io,zipfile,re
from decimal import Decimal
from collections import defaultdict
HEADER=["Round","Material","Lab","Apparatus","ρ","L","Th","Tc","Tm","λexp","U(λexp)"]
OUT=["Round","Material","Lab","Count","NonzeroDifferenceCount","MaxAbsDifference_K"]
MEMBER="LNE_NIST_InterlabData2016.csv"
def calculate(raw,member,round_number,materials):
    if len(raw)>1_000_000 or member!=MEMBER or type(round_number) is not int or not 1<=round_number<=3 or type(materials) is not list or not materials or len(materials)>9 or any(type(v) is not int or not 1<=v<=9 for v in materials) or len(set(materials))!=len(materials):
        raise ValueError("bounds or source member")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        if len(names)!=2 or set(names)!={"Readme.txt",MEMBER} or sum(x.file_size for x in z.infolist())>200_000:
            raise ValueError("archive structure")
        b=z.read(member)
    reader=csv.DictReader(io.StringIO(b.decode("utf-8-sig"),newline=""))
    if reader.fieldnames!=HEADER: raise ValueError("exact header")
    groups=defaultdict(list); allrows=0
    for r in reader:
        allrows+=1
        if allrows>2500 or None in r or any(v is None for v in r.values()):raise ValueError("row shape")
        keys=[]
        for k in ("Round","Material","Lab"):
            if not re.fullmatch(r"[1-9]",r[k]):raise ValueError("numeric source label")
            keys.append(int(r[k]))
        temps=[]
        for k in ("Th","Tc","Tm"):
            if not re.fullmatch(r"[0-9]{2,3}\.[0-9]{2}",r[k]):raise ValueError("temperature lexical precision")
            temps.append(Decimal(r[k]))
        if keys[0]!=round_number or keys[1] not in materials:continue
        h,c,m=temps
        groups[tuple(keys)].append(abs(m-(h+c)/2))
    if not groups or set(g[1] for g in groups)!=set(materials):raise ValueError("missing requested group")
    s=io.StringIO(newline="");w=csv.writer(s,lineterminator="\n");w.writerow(OUT)
    for key,vals in sorted(groups.items()):
        w.writerow([*key,len(vals),sum(v!=0 for v in vals),f"{max(vals):.3f}"])
    return s.getvalue().encode(),{"all_rows":allrows,"selected_rows":sum(map(len,groups.values())),"groups":len(groups)}
