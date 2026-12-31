"""Non-mutating source-presence gate. This example requires a reliable PDF text layer."""
import json, re, subprocess, sys
from pathlib import Path
from evaluate import KEYS, unique, reject_constant

def source_presence(pdf: Path, page: int, label: str) -> bool:
    txt=subprocess.check_output(["pdftotext","-f",str(page),"-l",str(page),"-layout",str(pdf),"-"],text=True)
    if not all(marker in txt for marker in ("Region and State","Vehicle-Miles","Subtotal","TOTALS")):
        raise ValueError("source text lacks required table anchors; abstain")
    count=sum(bool(re.match(r"^\s*"+re.escape(label)+r"\s+(?:\d|-)\s*",line)) for line in txt.splitlines())
    if count>1: raise ValueError("ambiguous source identity")
    return count==1

def check(pdf, raw):
    obj=json.loads(raw,object_pairs_hook=unique,parse_constant=reject_constant)
    findings=[]
    for row in obj["rows"]:
        present=source_presence(pdf,row["page"],row["state"])
        if not present and any(v is not None for v in row["values"]):
            findings.append({"page":row["page"],"state":row["state"],"reason":"values supplied for absent printed row"})
        if present and all(v is None for v in row["values"]):
            findings.append({"page":row["page"],"state":row["state"],"reason":"entire present row was omitted"})
    return {"pass":not findings,"findings":findings,"action":"accept presence only" if not findings else "quarantine for review; no value rewriting"}
if __name__=="__main__":
    pdf=Path(sys.argv[1])
    out={name:check(pdf,Path(name+".json").read_text()) for name in ("direct","structured")}
    Path("presence_checks.json").write_text(json.dumps(out,indent=2)+"\n")
    print(json.dumps(out,indent=2))
