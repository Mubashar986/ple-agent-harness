import argparse, csv, io, json, sys, zipfile
from pathlib import PurePosixPath
p=argparse.ArgumentParser()
p.add_argument('--source', required=True)
p.add_argument('tool',choices=['list_files','inspect_schema'])
a=p.parse_args()
with zipfile.ZipFile(a.source) as z:
    names=[i.filename for i in z.infolist() if not i.is_dir() and PurePosixPath(i.filename).suffix.lower()=='.csv']
    if a.tool=='list_files':
        out={'tool':a.tool,'members':names,'count':len(names)}
    else:
        out={'tool':a.tool,'headers':{name:next(csv.reader(io.TextIOWrapper(z.open(name),encoding='utf-8-sig'))) for name in names},'documented_missing':'NA','documented_pm25_unit':'ug/m^3','source_reference':'https://doi.org/10.24432/C5RK5G'}
    print(json.dumps(out,indent=2))
