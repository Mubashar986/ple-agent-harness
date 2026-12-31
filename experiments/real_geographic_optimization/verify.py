"""Independent tour scorer. Does not import either generated solver."""
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP, localcontext
import csv, json, sys, hashlib
source, result = map(Path, sys.argv[1:3])
assert hashlib.sha256(source.read_bytes()).hexdigest() == "abdd86fd061acef713a571750a8f290cef804fe6b61eb768f8623be7ad8038bd"
coordinates = {}
for line in source.read_text().split("NODE_COORD_SECTION",1)[1].splitlines():
    p=line.split()
    if not p or p == ["EOF"]: continue
    i,x,y=p; i=int(i); assert i not in coordinates
    coordinates[i]=(Decimal(x), Decimal(y))
assert len(coordinates)==38 and len(set(coordinates.values()))==38
def distance(i,j):
    with localcontext() as ctx:
        ctx.prec=45
        dx=coordinates[i][0]-coordinates[j][0]; dy=coordinates[i][1]-coordinates[j][1]
        return int((dx*dx+dy*dy).sqrt().quantize(Decimal(1),rounding=ROUND_HALF_UP))
checks=[]
def check(label,ok):
    checks.append((label,bool(ok)))
    assert ok,label
costs={}
routes={}
for name in ("baseline","optimal"):
    with (result/f"{name}.csv").open(newline="") as f:
        rd=csv.DictReader(f)
        check(name+" schema",rd.fieldnames==["step","node","next_node","edge_cost"])
        rows=[tuple(int(row[k]) for k in rd.fieldnames) for row in rd]
    check(name+" count",len(rows)==38)
    route=[r[1] for r in rows]
    check(name+" permutation",set(route)==set(coordinates) and len(set(route))==38)
    check(name+" canonical start",route[0]==min(coordinates))
    check(name+" continuous closure",[r[2] for r in rows]==route[1:]+route[:1])
    for step,i,j,d in rows:
        check(f"{name} edge {step}",d==distance(i,j))
    check(name+" ordered steps",[r[0] for r in rows]==list(range(1,39)))
    costs[name]=sum(distance(i,j) for _,i,j,_ in rows); routes[name]=route
remaining=set(coordinates); i=min(remaining); exact=[i]; remaining.remove(i)
while remaining:
    i=min(remaining,key=lambda j:(distance(exact[-1],j),j));exact.append(i);remaining.remove(i)
check("nearest-neighbor tie rule",routes["baseline"]==exact)
report=json.loads((result/"report.json").read_text())
check("reference optimum",costs["optimal"]==6656)
check("reported baseline",report["baseline_cost"]==costs["baseline"])
check("reported optimum",report["optimal_cost"]==costs["optimal"])
check("solver status",report["solver_status"]==0)
check("solver bound",report["mip_dual_bound"]==costs["optimal"])
check("solver gap",report["mip_gap"]==0)
check("n",report["n"]==38)
check("iteration telemetry",report["iterations"]>=1 and report["cuts"]>=0)
print(json.dumps({"checks_passed":len(checks),"checks_total":len(checks),"costs":costs,"improvement_percent":100*(1-costs["optimal"]/costs["baseline"]),"published_reference":6656,"source":"https://www.math.uwaterloo.ca/tsp/world/djlog.html"},indent=2))
