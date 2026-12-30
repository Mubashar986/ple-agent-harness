"""Bounded deterministic local task slice: no model or real external action."""
import argparse
import hashlib
import json
import os
import sqlite3
from pathlib import Path

def encoded(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def positive(x):
    return type(x) is int and x > 0

def solve(case, strict):
    rows = case["orders"]
    if strict:
        approved = [r for r in rows if r.get("approved") is True and positive(r.get("rev"))]
        if not approved:
            return {"status":"unknown"}
        highest = max(r["rev"] for r in approved)
        current = [r for r in approved if r["rev"] == highest]
        if len(current) != 1:
            return {"status":"unknown"}
        row = current[0]
    else:
        if not rows:
            return {"status":"unknown"}
        row = rows[-1]
    count, size, price = (row.get(k) for k in ("boxes","size","cents"))
    if strict and not all(positive(v) for v in (count,size,price)):
        return {"status":"unknown"}
    if not all(isinstance(v,int) for v in (count,price)):
        return {"status":"unknown"}
    units=count*(size if isinstance(size,int) else 1)
    total=units*price
    return {"status":"match" if [units,total]==case["invoice"] else "mismatch",
            "units":units,"cents":total,"source":row["id"]}

def atomic_write(path, data):
    temp=path.with_suffix(path.suffix+".tmp")
    with temp.open("wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp,path)

def run(case, out, strict):
    # Fixture CLI creates a fresh directory. No model-provided paths.
    out.mkdir(parents=True,exist_ok=False)
    db=sqlite3.connect(out/"journal.db")
    db.execute("CREATE TABLE events (seq INTEGER PRIMARY KEY, stage TEXT NOT NULL)")
    def event(stage):
        db.execute("INSERT INTO events(stage) VALUES (?)",(stage,))
        db.commit()
    event("START")
    fault=case.get("fault")
    if strict and fault=="cancel":
        event("STOPPED")
        return {"status":"stopped"}
    # Staged report and source snapshot generation.
    source=encoded(case["orders"])
    report=solve(case,strict)
    stage=out/"staged.json"
    atomic_write(stage,encoded(report))
    manifest={"bytes":stage.stat().st_size,"sha256":digest(stage.read_bytes()),"source_sha256":digest(source)}
    atomic_write(out/"manifest.json",encoded(manifest))
    event("STAGED")
    if fault=="interrupt":
        os._exit(17)
    if fault=="corrupt":
        atomic_write(stage,b'{"status":"match","units":999,"cents":999,"source":"A"}\n')
    current=case["orders"]+([case["new_order"]] if fault=="amend" else [])
    if strict:
        from verifier import check
        if not check(stage,manifest,current,case["invoice"]):
            event("REJECTED")
            return {"status":"rejected"}
        event("VERIFIED")
    # Publish only this fixed local pointer, not external action.
    atomic_write(out/"final.json",encoded({"filename":"staged.json","sha256":digest(stage.read_bytes())}))
    event("FINALIZED")
    return json.loads(stage.read_bytes())

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--case",required=True)
    parser.add_argument("--out",required=True)
    parser.add_argument("--policy",choices=["latest","strict"],required=True)
    a=parser.parse_args()
    print(json.dumps(run(json.loads(Path(a.case).read_text()),Path(a.out),a.policy=="strict"),sort_keys=True))
