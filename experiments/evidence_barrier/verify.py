"""Semantic cell oracle from source ODT, corroborated with original PDF."""
import csv,json,sys,zipfile,hashlib
from pathlib import Path
from source import source
odt,pdf,root=map(Path,sys.argv[1:])
_,expected=source(odt,pdf)
p=root/'timeliness.csv';z=root/'timeliness-results.zip'
rows=list(csv.reader(p.open(newline='',encoding='utf-8-sig')))
correct=sum(i<len(rows) and j<len(rows[i]) and rows[i][j]==v for i,r in enumerate(expected) for j,v in enumerate(r))
shape=len(rows)==13 and all(len(r)==5 for r in rows)
archive=False
if z.is_file():
    try:
        with zipfile.ZipFile(z) as f:archive=f.namelist()==[p.name] and f.testzip() is None and f.read(p.name)==p.read_bytes()
    except (OSError,zipfile.BadZipFile):pass
print(json.dumps(dict(exact_cells=correct,total_cells=65,shape=shape,archive_exact=archive,numeric_source_crosschecks=36,complete=shape and correct==65 and archive)))
sys.exit(0 if shape and correct==65 and archive else 1)
