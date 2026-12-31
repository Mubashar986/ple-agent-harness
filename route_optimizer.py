"""Bounded classical optimization for authorized, benign historical EUC_2D benchmarks.

This does not model road networks, physical navigation, or operational targeting.
"""
from __future__ import annotations
import csv, hashlib, io, json, math, time
from decimal import Decimal, InvalidOperation, localcontext, ROUND_HALF_UP
from itertools import combinations

MAX_POINTS=60
MAX_SOURCE_BYTES=128_000
MAX_ROUNDS=25
MAX_SOLVER_SECONDS=15.0

def parse_euc2d(raw):
    if len(raw)>MAX_SOURCE_BYTES:
        raise ValueError("TSP source too large")
    header={};points={};section=False;ended=False
    for line in raw.decode("utf-8-sig").splitlines():
        line=line.strip()
        if not line:continue
        if ended:raise ValueError("content after EOF")
        if line=="EOF":
            if not section:raise ValueError("EOF before coordinates")
            ended=True;continue
        if line=="NODE_COORD_SECTION":
            if section:raise ValueError("repeated coordinate section")
            section=True;continue
        if not section:
            if ":" not in line:raise ValueError("invalid TSPLIB header")
            key,value=(x.strip() for x in line.split(":",1))
            if key=="COMMENT":continue
            if key in header:raise ValueError("duplicate TSPLIB header")
            if key not in ("NAME","TYPE","DIMENSION","EDGE_WEIGHT_TYPE"):raise ValueError("unsupported TSPLIB header")
            header[key]=value
        else:
            parts=line.split()
            if len(parts)!=3:raise ValueError("invalid coordinate row")
            try:
                i=int(parts[0]);x,y=(Decimal(v) for v in parts[1:])
            except (ValueError,InvalidOperation):raise ValueError("invalid coordinate") from None
            if i in points or not 1<=i<=1_000_000 or any(not v.is_finite() or abs(v)>10_000_000 or v.as_tuple().exponent < -12 for v in (x,y)):
                raise ValueError("duplicate, nonfinite or out-of-range point")
            points[i]=(x,y)
            if len(points)>MAX_POINTS:raise ValueError("too many points")
    try:n=int(header["DIMENSION"])
    except (KeyError,ValueError):raise ValueError("invalid dimension") from None
    if not section or header.get("TYPE")!="TSP" or header.get("EDGE_WEIGHT_TYPE")!="EUC_2D" or not 3<=n<=MAX_POINTS or len(points)!=n:
        raise ValueError("requires complete symmetric EUC_2D points")
    if len(set(points.values()))!=n:raise ValueError("coincident points unsupported")
    return dict(sorted(points.items()))

def rounded_dist(a,b):
    with localcontext() as ctx:
        ctx.prec=70
        dx,dy=a[0]-b[0],a[1]-b[1]
        return int((dx*dx+dy*dy).sqrt().quantize(Decimal(1),rounding=ROUND_HALF_UP))

def rows_from_route(route, distances):
    return [(k+1,a,b,distances[tuple(sorted((a,b)))]) for k,(a,b) in enumerate(zip(route,route[1:]+route[:1]))]

def nearest(ids,distances):
    left=set(ids);route=[min(left)];left.remove(route[0])
    while left:
        a=route[-1];b=min(left,key=lambda v:(distances[tuple(sorted((a,v)))],v))
        left.remove(b);route.append(b)
    return route

def components(adj):
    remaining=set(adj);out=[]
    while remaining:
        stack=[min(remaining)];group=set()
        while stack:
            u=stack.pop()
            if u in group:continue
            group.add(u);stack.extend(adj[u]-group)
        remaining-=group;out.append(group)
    return out

def solve(points):
    import numpy as np
    from scipy import sparse
    from scipy.optimize import Bounds,LinearConstraint,milp
    ids=list(points);edges=list(combinations(ids,2));n=len(ids);m=len(edges)
    distances={(a,b):rounded_dist(points[a],points[b]) for a,b in edges}
    c=np.array([distances[e] for e in edges],dtype=float)
    index={i:k for k,i in enumerate(ids)}
    cols=[];r=[]
    for j,(a,b) in enumerate(edges):r.extend([index[a],index[b]]);cols.extend([j,j])
    A=sparse.coo_matrix((np.ones(len(r)),(r,cols)),shape=(n,m)).tocsc()
    lower=np.full(n,2.0);upper=lower.copy();known=set();cuts=0;started=time.monotonic()
    for iteration in range(1,MAX_ROUNDS+1):
        left=MAX_SOLVER_SECONDS-(time.monotonic()-started)
        if left<=0:raise ValueError("optimizer time budget exhausted")
        result=milp(c,integrality=np.ones(m),bounds=Bounds(np.zeros(m),np.ones(m)),
                    constraints=LinearConstraint(A,lower,upper),options={"time_limit":left,"mip_rel_gap":0.0})
        if result.status!=0 or result.x is None:
            raise ValueError("solver has no certified optimal relaxation")
        if np.max(np.abs(result.x-np.round(result.x)))>1e-7 or np.min(result.x)<-1e-7 or np.max(result.x)>1+1e-7:
            raise ValueError("nonintegral solver output")
        adj={i:set() for i in ids}
        for (a,b),v in zip(edges,result.x):
            if v>.5:adj[a].add(b);adj[b].add(a)
        if any(len(v)!=2 for v in adj.values()):raise ValueError("degree violation")
        groups=components(adj)
        if len(groups)==1:
            start=min(ids);route=[start];previous=start;current=min(adj[start])
            while current!=start:
                if current in route or len(route)>=n:raise ValueError("premature cycle")
                route.append(current);nxt=next(iter(adj[current]-{previous}));previous,current=current,nxt
            if set(route)!=set(ids) or len(route)!=n:raise ValueError("invalid cycle")
            rows=rows_from_route(route,distances);cost=sum(r[-1] for r in rows)
            bound=getattr(result,"mip_dual_bound",None);gap=getattr(result,"mip_gap",None)
            if not all(v is not None and math.isfinite(float(v)) for v in (bound,gap,result.fun)):
                raise ValueError("missing solver certificate")
            if abs(float(bound)-cost)>1e-6 or abs(float(result.fun)-cost)>1e-6 or abs(float(gap))>1e-9:
                raise ValueError("objective/bound/gap mismatch")
            base=nearest(ids,distances);base_cost=sum(r[-1] for r in rows_from_route(base,distances))
            if cost>base_cost:raise ValueError("optimum worse than feasible baseline")
            return rows,{"n":n,"edge_variables":m,"nearest_neighbor_cost":base_cost,
                "optimal_cost":cost,"mip_dual_bound":int(round(bound)),"mip_gap":float(gap),
                "solver_status":int(result.status),"solver_iterations":iteration,"subtour_cuts":cuts}
        new=[]
        for group in groups:
            # Each disconnected cycle must be cut. Canonicalize complementary sets.
            key=frozenset(group);comp=frozenset(set(ids)-group)
            key=min((key,comp),key=lambda x:(len(x),tuple(sorted(x))))
            if key in known:continue
            known.add(key)
            col=[j for j,(a,b) in enumerate(edges) if (a in key)!=(b in key)]
            if not col:raise ValueError("invalid cut")
            new.append(col)
        if not new:raise ValueError("subtour progress stopped")
        rr=[];cc=[]
        for k,col in enumerate(new):rr.extend([k]*len(col));cc.extend(col)
        added=sparse.coo_matrix((np.ones(len(rr)),(rr,cc)),shape=(len(new),m)).tocsc()
        A=sparse.vstack([A,added],format="csc");lower=np.concatenate([lower,np.full(len(new),2.)]);upper=np.concatenate([upper,np.full(len(new),np.inf)])
        cuts+=len(new)
    raise ValueError("subtour round bound exhausted")

def make_route(raw,source_url):
    if not isinstance(source_url,str) or not source_url.startswith("https://") or len(source_url)>300:
        raise ValueError("invalid source citation")
    rows,report=solve(parse_euc2d(raw))
    report.update({"source_url":source_url,"source_sha256":hashlib.sha256(raw).hexdigest(),
                   "metric":"TSPLIB EUC_2D; nearest integer coordinate units",
                   "scope":"Historical mathematical benchmark, not road distance, travel guidance or safety certification."})
    buf=io.StringIO();w=csv.writer(buf,lineterminator="\n")
    w.writerow(["step","node","next_node","edge_cost"]);w.writerows(rows)
    return buf.getvalue().encode("utf-8"),(json.dumps(report,sort_keys=True,indent=2)+"\n").encode("utf-8"),report
