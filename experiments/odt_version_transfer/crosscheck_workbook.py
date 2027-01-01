"""Cross-check actual workbook values, with source version pinned; no production parser."""
import hashlib,sys
from pathlib import Path
import openpyxl
from source import source
odt,pdf,xlsx=map(Path,sys.argv[1:])
assert hashlib.sha256(xlsx.read_bytes()).hexdigest()=="8217c9d4949f03658dd7df1b93c02346fde79046d9a29aad3af029614df5603a"
_,rows=source(odt,pdf)
w=openpyxl.load_workbook(xlsx,data_only=True)['Table 6']
checks=0
for i,row in enumerate(rows[1:],4):
    for j,val in zip((8,13,15),row[2:]):
        x=w.cell(i,j).value
        assert abs(float(x)-float(val.rstrip('r')))<=.0500001,(i,j,x,val)
        checks+=1
print(f"{checks} actual workbook rounding checks")
