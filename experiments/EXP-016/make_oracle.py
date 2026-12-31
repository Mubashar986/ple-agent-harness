import openpyxl, json, subprocess, re, sys
from pathlib import Path
source=Path(sys.argv[1])
states=["Alaska","California","Connecticut","District of Columbia","Florida","Hawaii","Illinois","Michigan","New York","Pennsylvania","Texas"]
keys=["sep_stations","sep_2026","sep_2025","sep_pct","aug_stations","aug_2026","aug_2025","aug_pct"]
w=openpyxl.load_workbook(source/"26septvt.xlsx",data_only=True,read_only=True)
rows=[]
discrepancies=[]
for p in (4,5,6):
    lookup={r[0]:list(r[3:11]) for r in w[f"Page {p}"].values if r[0] in states}
    t=subprocess.check_output(["pdftotext","-f",str(p),"-l",str(p),"-layout",str(source/"26septvt.pdf"),"-"],text=True)
    for s in states:
        matches=[line.strip()[len(s):].split() for line in t.splitlines() if re.match(r"^\s*"+re.escape(s)+r"\s+\d",line)]
        vals=lookup.get(s,[None]*8)
        if matches:
            assert len(matches)==1
            pdf=[float(x.replace(",","")) for x in matches[0]]
            if pdf!=vals: discrepancies.append(dict(page=p,state=s,pdf=pdf,workbook=vals))
            vals=[int(x) if i not in (3,7) else x for i,x in enumerate(pdf)]
        else:
            if vals!=[None]*8: discrepancies.append(dict(page=p,state=s,pdf=[None]*8,workbook=vals))
            vals=[None]*8
        rows.append(dict(page=p,state=s,**dict(zip(keys,vals))))
assert len(rows)==33 and sum(v is None for r in rows for v in r.values())==8
Path("oracle.json").write_text(json.dumps(rows,indent=2)+"\n")
Path("discrepancies.json").write_text(json.dumps(discrepancies,indent=2)+"\n")
