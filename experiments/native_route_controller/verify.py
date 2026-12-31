"""Independent exact rational distance scorer; no import from optimizer."""
from decimal import Decimal
from fractions import Fraction
from math import isqrt
from pathlib import Path
import csv,hashlib,json,sys,zipfile

source,root=map(Path,sys.argv[1:3])
ref=int(sys.argv[3]);expected_hash=sys.argv[4];expected_n=int(sys.argv[5]);source_url=sys.argv[6]
raw=source.read_bytes()
assert hashlib.sha256(raw).hexdigest()==expected_hash
coords={}
for line in raw.decode().split("NODE_COORD_SECTION",1)[1].splitlines():
    p=line.split()
    if not p or p==["EOF"]:continue
    i,x,y=p;i=int(i);assert i not in coords
    coords[i]=(Fraction(Decimal(x)),Fraction(Decimal(y)))
assert len(coords)==expected_n and len(set(coords.values()))==expected_n
# Squared rational distance N/D: independently compute floor(sqrt(N/D)+1/2).
def dist(a,b):
    x,y=coords[a];u,v=coords[b];s=(x-u)**2+(y-v)**2
    N,D=s.numerator,s.denominator
    k=isqrt(N//D)
    return k+int(4*N>=D*(2*k+1)**2)
checks=[]
def check(name,condition):
    checks.append(name);assert condition,name
with (root/"optimal-route.csv").open(newline="") as f:
    reader=csv.DictReader(f);check("CSV schema",reader.fieldnames==["step","node","next_node","edge_cost"])
    rows=[tuple(int(r[k]) for k in reader.fieldnames) for r in reader]
check("one row per point",len(rows)==expected_n)
route=[r[1] for r in rows]
check("each real location exactly once",len(set(route))==len(route) and set(route)==set(coords))
check("canonical starting ID and direction",route[0]==min(coords) and route[1]<route[-1])
check("closure and continuity",[r[2] for r in rows]==route[1:]+route[:1])
check("ordered steps",[r[0] for r in rows]==list(range(1,len(rows)+1)))
for step,a,b,c in rows:check("distance "+str(step),c==dist(a,b))
cost=sum(dist(a,b) for _,a,b,_ in rows);check("published optimum",cost==ref)
left=set(coords);base=[min(left)];left.remove(base[0])
while left:
    j=min(left,key=lambda y:(dist(base[-1],y),y));left.remove(j);base.append(j)
base_cost=sum(dist(a,b) for a,b in zip(base,base[1:]+base[:1]))
r=json.loads((root/"optimal-audit.json").read_text())
check("actual source hash",r["source_sha256"]==expected_hash)
check("source citation",r["source_url"]==source_url)
check("n",r["n"]==expected_n)
check("edge variables",r["edge_variables"]==expected_n*(expected_n-1)//2)
check("baseline",r["nearest_neighbor_cost"]==base_cost)
check("optimal cost",r["optimal_cost"]==cost)
check("dual bound",r["mip_dual_bound"]==cost)
check("solver status",r["solver_status"]==0)
check("zero gap",r["mip_gap"]==0)
check("solver iterations",1<=r["solver_iterations"]<=25 and r["subtour_cuts"]>=0)
check("scope",r["metric"].startswith("TSPLIB EUC_2D") and "not road distance" in r["scope"])
if (root/"optimal-results.zip").exists():
    with zipfile.ZipFile(root/"optimal-results.zip") as z:
        check("exact archive members",z.namelist()==["optimal-audit.json","optimal-route.csv"])
        check("ZIP CRC",z.testzip() is None)
        for n in z.namelist():check("actual member bytes "+n,z.read(n)==(root/n).read_bytes())
elif "--require-zip" in sys.argv:raise AssertionError("requested ZIP absent")
print(json.dumps({"checks_passed":len(checks),"checks_total":len(checks),"verified_points":len(coords),"independently_scored_edges":len(rows),"baseline_cost":base_cost,"exact_optimal_cost":cost,"published_reference":ref,"improvement_percent":100*(1-cost/base_cost),"archive_verified":(root/"optimal-results.zip").exists(),"report":r},sort_keys=True,indent=2))
