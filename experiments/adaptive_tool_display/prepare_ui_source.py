import csv,io,sys,zipfile,hashlib
from pathlib import Path
archive,dest=map(Path,sys.argv[1:3])
assert hashlib.sha256(archive.read_bytes()).hexdigest()=="68d6a6813261bf8ecf79d8d7cc82b665bd5e9e6800c7705a16e671688c78e491"
with zipfile.ZipFile(archive) as z: original=list(csv.DictReader(io.StringIO(z.read("slump_test.data").decode("ascii"))))
fields={"slump_cm":"SLUMP(cm)","flow_cm":"FLOW(cm)","strength_28d_mpa":"Compressive Strength (28-day)(Mpa)"}
assert len(original)==103
dest.parent.mkdir(parents=True,exist_ok=True)
with dest.open("w",newline="") as f:
 w=csv.DictWriter(f,fieldnames=list(fields));w.writeheader();w.writerows({k:r[v] for k,v in fields.items()} for r in original)
