"""Independent local contract checker (same researcher, no expected answers imported)."""
import hashlib
import json

def check(path,manifest,orders,invoice):
    data=path.read_bytes()
    if len(data)!=manifest["bytes"] or hashlib.sha256(data).hexdigest()!=manifest["sha256"]:
        return False
    source=(json.dumps(orders, sort_keys=True, separators=(",", ":"))+"\n").encode()
    if hashlib.sha256(source).hexdigest()!=manifest["source_sha256"]:
        return False
    try:
        actual=json.loads(data)
        valid=sorted([x for x in orders if x.get("approved") is True and type(x.get("rev")) is int and x["rev"]>0],key=lambda x:x["rev"],reverse=True)
        expected={"status":"unknown"}
        if valid and (len(valid)==1 or valid[0]["rev"]>valid[1]["rev"]):
            order=valid[0]
            values=[order.get(k) for k in ["boxes","size","cents"]]
            if all(type(x) is int and x>0 for x in values):
                units=sum(values[1] for _ in range(values[0])) if values[0]<=10000 else values[0]*values[1]
                total=units*values[2]
                expected={"status":"match" if invoice==[units,total] else "mismatch","units":units,"cents":total,"source":order["id"]}
        return actual==expected
    except (ValueError,KeyError,TypeError):
        return False
