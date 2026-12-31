"""Evaluate actual JSON outputs. No fabricated test data. Source PDF governs extraction."""
import json, math, sys
from pathlib import Path

KEYS=("sep_stations","sep_2026","sep_2025","sep_pct","aug_stations","aug_2026","aug_2025","aug_pct")

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out: raise ValueError(f"duplicate key: {k}")
        out[k]=v
    return out

def reject_constant(token):
    raise ValueError(f"non-finite token: {token}")

def audit(raw, oracle):
    expected=[(r["page"],r["state"]) for r in oracle]
    result={"syntax_valid":False,"shape_valid":False,"semantic_pass":False,"metric_correct":None,"metric_total":len(oracle)*8,"identity_correct":None,"identity_total":len(oracle)*2,"errors":[]}
    try:
        if len(raw)>100_000: raise ValueError("response exceeds limit")
        obj=json.loads(raw,object_pairs_hook=unique,parse_constant=reject_constant)
        result["syntax_valid"]=True
        if not isinstance(obj,dict) or set(obj)!={"rows"} or not isinstance(obj["rows"],list): raise ValueError("invalid root")
        rows=obj["rows"]
        if len(rows)!=len(oracle): raise ValueError("incorrect row count")
        for row in rows:
            if not isinstance(row,dict) or set(row)!={"page","state","values"} or type(row["page"]) is not int or type(row["state"]) is not str or not isinstance(row["values"],list) or len(row["values"])!=8: raise ValueError("invalid row")
            if any(v is not None and (type(v) not in (int,float) or not math.isfinite(v)) for v in row["values"]): raise ValueError("invalid value")
        identities=[(r["page"],r["state"]) for r in rows]
        if len(set(identities))!=len(expected): raise ValueError("duplicate row identity")
        result["shape_valid"]=True
        correct=0; ids=0
        for r,g in zip(rows,oracle):
            ids+=int(r["page"]==g["page"])+int(r["state"]==g["state"])
            for key,v in zip(KEYS,r["values"]):
                if (r["page"],r["state"])==(g["page"],g["state"]) and v==g[key]:
                    correct+=1
                else:
                    result["errors"].append({"page":g["page"],"state":g["state"],"field":key,"expected":g[key],"actual":v})
        result["metric_correct"]=correct
        result["identity_correct"]=ids
        result["semantic_pass"]=correct==result["metric_total"] and ids==result["identity_total"] and identities==expected
    except (ValueError,TypeError,OverflowError) as e: result["errors"].append(str(e))
    return result

def main():
    root=Path(sys.argv[1] if len(sys.argv)>1 else ".")
    oracle=json.loads((root/"oracle.json").read_text())
    a=audit((root/"direct.json").read_text(),oracle)
    b=audit((root/"structured.json").read_text(),oracle)
    output={"direct":a,"structured":b,"ui_seconds":{"direct":18.6,"structured":26.0},"source_conflict_rows":len(json.loads((root/"discrepancies.json").read_text())),"official_ple_task":False,"actual_model_runs":2,"conditions_per_model":2,"model":"gemini-helium","source_authority":"printed PDF","structured_capture":"rendered JSON code block, underlying API payload not inspected","image_order":{"direct":[4,5,6],"structured":[5,6,4]}}
    (root/"checks.json").write_text(json.dumps(output,indent=2)+"\n")
    print(json.dumps(output,indent=2))
if __name__=="__main__": main()
