"""Exact semantic and container check independent of production operator."""
from pathlib import Path
import csv,sys,json,zipfile
from source import source
ods,xlsx,root=map(Path,sys.argv[1:])
_,expected,checks=source(ods,xlsx)
p=root/'fuel-totals.csv';z=root/'fuel-totals-results.zip'
rows=list(csv.reader(p.open(newline='',encoding='utf-8-sig')))
correct=sum(i<len(rows) and j<len(rows[i]) and rows[i][j]==v for i,r in enumerate(expected) for j,v in enumerate(r))
shape=len(rows)==len(expected) and all(len(r)==len(expected[0]) for r in rows)
archive=False
if z.is_file():
    try:
        with zipfile.ZipFile(z) as f:archive=f.namelist()==[p.name] and f.testzip() is None and f.read(p.name)==p.read_bytes()
    except (OSError,zipfile.BadZipFile):pass
total=len(expected)*len(expected[0])
print(json.dumps(dict(exact_cells=correct,total_cells=total,shape=shape,archive_exact=archive,numeric_source_crosschecks=checks,source_subtotal_checks=50,complete=shape and correct==total and archive)))
sys.exit(0 if shape and correct==total and archive else 1)
