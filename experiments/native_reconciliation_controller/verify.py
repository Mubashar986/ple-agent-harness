"""Independent SQL audit from original source archive, not native tool code."""
import csv,hashlib,io,json,sqlite3,sys,zipfile,datetime,calendar
from pathlib import Path
root=Path(sys.argv[2]);require="--require-zip" in sys.argv
archive=Path(sys.argv[1]);checks=[]
def ck(n,b):
    checks.append((n,bool(b)))
    if not b:raise AssertionError(n)
ck("archive hash",hashlib.sha256(archive.read_bytes()).hexdigest()=="b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401")
db=sqlite3.connect(":memory:")
digests={}
with zipfile.ZipFile(archive) as z:
    for s in ["hour","day"]:
        raw=z.read(s+".csv");digests[s]=hashlib.sha256(raw).hexdigest()
        db.execute(f"create table {s}(d text,w integer,c integer,r integer,t integer,h integer)")
        db.executemany(f"insert into {s} values(?,?,?,?,?,?)",[(x["dteday"],int(x["workingday"]),int(x["casual"]),int(x["registered"]),int(x["cnt"]),int(x["hr"]) if s=="hour" else -1) for x in csv.DictReader(io.StringIO(raw.decode()))])
def q(sql):return db.execute(sql).fetchall()
ck("unique daily",q("select count(*)=count(distinct d) from day")[0][0])
ck("unique hourly",q("select count(*)=count(distinct d||':'||h) from hour")[0][0])
for table in ["day","hour"]:ck(table+" count identity",q(f"select count(*) from {table} where c+r<>t")[0][0]==0)
day_rows=q("select d,w,c,r,t from day order by d");hours=q("select d,w,sum(c),sum(r),sum(t) from hour group by d,w order by d")
ck("equal daily coverage",len(day_rows)==len(hours))
for x,y in zip(day_rows,hours):ck("day "+x[0],x==y)
expected=q("""select substr(d.d,1,7),d.w,count(*),sum(h.n),count(*)*24-sum(h.n),sum(d.c),sum(d.r),sum(d.t) from day d join (select d,count(*) n from hour group by d) h on d.d=h.d group by substr(d.d,1,7),d.w order by 1,2""")
rows=list(csv.reader((root/"bike-monthly.csv").open()))
ck("header",rows[0]==["month","workingday","days","observed_hours","absent_hour_slots","casual","registered","rentals","rentals_per_observed_hour"])
ck("group count",len(rows)-1==len(expected))
for row,exp in zip(rows[1:],expected):
    for i,v in enumerate(exp):ck("group "+str(exp[:2])+" field "+str(i),row[i]==str(v))
    ck("group mean",row[-1]==f"{exp[-1]/exp[3]:.6f}")
start,end,days,c,r,t=q("select min(d),max(d),count(*),sum(c),sum(r),sum(t) from day")[0]
h=q("select count(*) from hour")[0][0]
a={"source_url":"https://doi.org/10.24432/C5W894","hour_sha256":digests["hour"],"day_sha256":digests["day"],"date_start":start,"date_end":end,"days":days,"observed_hours":h,"calendar_hour_slots":24*days,"absent_hour_slots":24*days-h,"daily_counts_reconciled":days,"monthly_groups":len(expected),"casual":c,"registered":r,"rentals":t,"scope":"Historical counts only; absent hour slots are not independently classified as zero or missing."}
got=json.loads((root/"bike-audit.json").read_text());ck("audit keys",set(a)==set(got))
for k,v in a.items():ck("audit "+k,got[k]==v)
if require:
    with zipfile.ZipFile(root/"bike-results.zip") as z:
        ck("archive names",z.namelist()==["bike-audit.json","bike-monthly.csv"])
        ck("archive CRC",z.testzip() is None)
        for n in z.namelist():ck("member "+n,z.read(n)==(root/n).read_bytes())
print(json.dumps({"checks_passed":sum(v for _,v in checks),"checks_total":len(checks),"audit":a,"archive_verified":require},indent=2))
