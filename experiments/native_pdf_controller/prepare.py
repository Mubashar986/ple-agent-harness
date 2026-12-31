"""Extract selected true measurements from the exact original UCI XLS archive."""
import hashlib,zipfile,xlrd,csv,sys
from pathlib import Path
p,out=map(Path,sys.argv[1:3])
assert hashlib.sha256(p.read_bytes()).hexdigest()=="dad85d14de8aee4e07479daa774e6b569a313715b71a3b92c95a07cf91c2c9a7"
with zipfile.ZipFile(p) as z: book=xlrd.open_workbook(file_contents=z.read("Concrete_Data.xls"))
s=book.sheet_by_index(0)
assert (s.nrows,s.ncols)==(1031,9)
assert s.cell_value(0,7)=="Age (day)" and "Concrete compressive strength" in s.cell_value(0,8)
out.parent.mkdir(parents=True,exist_ok=True)
with out.open("w",newline="") as f:
    w=csv.writer(f,lineterminator="\n");w.writerow(["age_days","strength_mpa"])
    for i in range(1,s.nrows):w.writerow([s.cell_value(i,7),s.cell_value(i,8)])
