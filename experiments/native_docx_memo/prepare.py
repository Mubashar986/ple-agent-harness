import csv,hashlib,io,sys,zipfile
from pathlib import Path
from openpyxl import load_workbook
p,out=map(Path,sys.argv[1:3])
assert hashlib.sha256(p.read_bytes()).hexdigest()=="cc7b2a4977c0a44e8221c91d9a7e5746b3c68186cff7e5c61c70af6432b98c7a"
with zipfile.ZipFile(p) as z:w=load_workbook(io.BytesIO(z.read("CCPP/Folds5x2_pp.xlsx")),read_only=True,data_only=True)
rows=iter(w.worksheets[0].values);assert next(rows)==("AT","V","AP","RH","PE")
with out.open("w",newline="") as f:
    writer=csv.writer(f,lineterminator="\n");writer.writerow(["temperature_degC","output_MW"])
    n=0
    for at,v,ap,rh,pe in rows:
        assert isinstance(at,(int,float)) and isinstance(pe,(int,float))
        writer.writerow([format(at,".2f"),format(pe,".2f")]);n+=1
    assert n==9568
w.close()
print(n,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size)
