"""Independent check of four native STEP pieces against the actual supplied source.
Uses OCCT low-level intersection/cut rather than trusting report or topology names.
"""
import argparse,json,itertools,math
from pathlib import Path
import cadquery as cq
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt

p=argparse.ArgumentParser()
p.add_argument('--source',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
p.add_argument('--verification',type=Path,required=True)
a=p.parse_args()
checks=[]; details={}
def check(name,passed,detail=None):
    checks.append({'name':name,'passed':bool(passed),'detail':detail})
def load(path):
    return cq.importers.importStep(str(path)).val()
def bounds(s):
    b=s.BoundingBox();return [b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]
def vol(s):
    return sum(x.Volume() for x in s.Solids())
def boolean(op,x,y):
    v=op(x.wrapped,y.wrapped);v.Build()
    if not v.IsDone():raise RuntimeError('OCCT boolean did not complete')
    return cq.Shape.cast(v.Shape())
def box(low,high):
    return cq.Shape.cast(BRepPrimAPI_MakeBox(gp_Pnt(*low),gp_Pnt(*high)).Shape())
def close(x,y,tol=0.0001):
    return isinstance(x,(float,int)) and math.isfinite(x) and abs(x-y)<=tol
source=load(a.source);b=bounds(source);mx=(b[0]+b[3])/2;my=(b[1]+b[4])/2
sv=vol(source)
check('source valid single solid',source.isValid() and len(source.Solids())==1 and sv>0)
check('exact outputs',sorted(i.name for i in a.out.iterdir())==['NE.step','NW.step','SE.step','SW.step','report.json'])
report=json.loads((a.out/'report.json').read_text())
check('report keys',set(report)=={'source_volume_mm3','split_x_mm','split_y_mm','parts','sum_volume_mm3','residual_mm3'})
check('report source volume',close(report['source_volume_mm3'],sv,0.002))
check('report split x',close(report['split_x_mm'],mx));check('report split y',close(report['split_y_mm'],my))
check('exact quadrant labels',set(report['parts'])=={'NE','NW','SE','SW'})
parts={}; vv={}
for n in ['NE','NW','SE','SW']:
    s=load(a.out/(n+'.step'));parts[n]=s;v=vol(s);vv[n]=v;q=bounds(s)
    check(n+' valid nonempty',s.isValid() and len(s.Solids())>=1 and v>0)
    east=n.endswith('E');north=n.startswith('N')
    check(n+' correct x side',q[0]>=mx-0.0001 if east else q[3]<=mx+0.0001,q)
    check(n+' correct y side',q[1]>=my-0.0001 if north else q[4]<=my+0.0001,q)
    # Independent reference: intersect source with padded quadrant boxes in original coordinates.
    lo=[mx if east else b[0]-1,my if north else b[1]-1,b[2]-1]
    hi=[b[3]+1 if east else mx,b[4]+1 if north else my,b[5]+1]
    ref=boolean(BRepAlgoAPI_Common,source,box(lo,hi)); rv=vol(ref)
    # Intersection common volume, not candidate reported value; bidirectional residual.
    common=boolean(BRepAlgoAPI_Common,s,ref);cv=vol(common)
    missing=max(0,rv-cv);extra=max(0,v-cv)
    check(n+' exact reference geometry within 0.02 mm3',missing+extra<=0.02,{'reference_mm3':rv,'candidate_mm3':v,'common_mm3':cv,'missing_mm3':missing,'extra_mm3':extra})
    r=report['parts'][n]
    check(n+' report keys',set(r)=={'file','volume_mm3','bounds_mm','solid_count'})
    check(n+' report filename',r['file']==n+'.step')
    check(n+' report volume',close(r['volume_mm3'],v,0.002))
    check(n+' report bounds',len(r['bounds_mm'])==6 and all(close(x,y) for x,y in zip(r['bounds_mm'],q)),q)
    check(n+' report solid count',r['solid_count']==len(s.Solids()))
    details[n]={'volume_mm3':v,'bounds_mm':q,'faces':len(s.Faces()),'solid_count':len(s.Solids()),'missing_mm3':missing,'extra_mm3':extra}
for n,m in itertools.combinations(parts,2):
    c=vol(boolean(BRepAlgoAPI_Common,parts[n],parts[m]))
    check(f'{n}/{m} disjoint interiors',c<=0.01,c)
total=sum(vv.values()); residual=total-sv
check('volume conservation',abs(residual)<=0.02,residual)
check('report sum',close(report['sum_volume_mm3'],total,0.002),total)
check('report residual',close(report['residual_mm3'],residual,0.002),residual)
v={'passed':sum(c['passed'] for c in checks),'total':len(checks),'exact_task_pass':all(c['passed'] for c in checks),'source_volume_mm3':sv,'sum_volume_mm3':total,'residual_mm3':residual,'split_x_mm':mx,'split_y_mm':my,'source_bounds_mm':b,'parts':details,'checks':checks}
a.verification.write_text(json.dumps(v,indent=2)+'\n')
print(json.dumps({k:v[k] for k in ('passed','total','exact_task_pass','source_volume_mm3','sum_volume_mm3','residual_mm3')},indent=2))
if not v['exact_task_pass']: print([c for c in checks if not c['passed']])
raise SystemExit(not v['exact_task_pass'])
