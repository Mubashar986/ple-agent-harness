from pathlib import Path
import json,sys,hashlib,zipfile
from route_optimizer import make_route
p=Path(sys.argv[1])
r=json.loads((p/'first-response.json').read_text())
assert r=={"tool":"route_verified","arguments":{"source":"historical-locations.tsp","source_url":"https://www.math.uwaterloo.ca/tsp/world/wi29.tsp","csv_name":"optimal-route.csv","audit_name":"optimal-audit.json"}}
a=r['arguments']; raw=(p/a['source']).read_bytes()
assert hashlib.sha256(raw).hexdigest()=="412a7aed609f2586ee53746b750f1ad6244a44ce0ad9f8d017a8987ae0664ce8"
csv,report_bytes,report=make_route(raw,a['source_url'])
(p/a['csv_name']).write_bytes(csv);(p/a['audit_name']).write_bytes(report_bytes)
receipt={"status":"success","files":{n:hashlib.sha256((p/n).read_bytes()).hexdigest() for n in [a['csv_name'],a['audit_name']]},"n":report['n'],"optimal_cost":report['optimal_cost'],"baseline_cost":report['nearest_neighbor_cost'],"mip_dual_bound":report['mip_dual_bound'],"mip_gap":report['mip_gap']}
(p/'first-receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print(json.dumps(receipt))
if (p/'second-response.json').exists():
    q=json.loads((p/'second-response.json').read_text())
    assert q['tool']=='package_verified' and set(q['arguments'])=={'files','zip_name'}
    assert sorted(q['arguments']['files'])==['optimal-audit.json','optimal-route.csv'] and q['arguments']['zip_name']=='optimal-results.zip'
    with zipfile.ZipFile(p/'optimal-results.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for n in sorted(q['arguments']['files']):
            info=zipfile.ZipInfo(n,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,(p/n).read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    result={"status":"success","zip_name":"optimal-results.zip","sha256":hashlib.sha256((p/'optimal-results.zip').read_bytes()).hexdigest(),"files":sorted(q['arguments']['files'])}
    (p/'second-receipt.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps(result))
