"""Exact compact view from original source, not answers."""
import csv,io,zipfile,sys,hashlib
from pathlib import Path
def source_view(path):
    with zipfile.ZipFile(path) as z:
        b=z.read("LNE_NIST_InterlabData2016.csv")
    assert hashlib.sha256(b).hexdigest()=="41c0aa5d168106273e64fda6ee6bc384d5cbda5b2b01f8e885238919dc290425"
    rows=list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"),newline="")))
    keys=["Round","Material","Lab","Th","Tc","Tm"]
    f=io.StringIO(newline="");w=csv.writer(f,lineterminator="\n");w.writerow(keys)
    for r in rows:
        if r["Round"]=="1" and r["Material"] in ("1","2"):w.writerow([r[k] for k in keys])
    return f.getvalue().encode()
if __name__=="__main__":Path(sys.argv[2]).write_bytes(source_view(Path(sys.argv[1])))
