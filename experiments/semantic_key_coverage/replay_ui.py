"""Execute four captured actual UI model plans on exact historical WDI JSON.
Usage: python replay_ui.py /path/to/verified/ple-agent-harness /path/to/source /path/to/captures /path/to/new/runs
"""
import csv,hashlib,json,sys,subprocess,zipfile
from pathlib import Path
repo,source,captures,output=map(lambda x:Path(x).resolve(),sys.argv[1:])
sys.path.insert(0,str(repo))
from typed_relational import build
from harness import build_verified_zip
spec=json.loads((repo/'experiments/semantic_key_coverage/protocol.json').read_text())
output.mkdir(exist_ok=False,parents=True)
results=[]
for item in spec['order']:
    dataset=item['dataset']; guard=item['contract']
    case=dataset+('-coverage' if guard else '-plain')
    root=output/case;root.mkdir()
    ds=spec['data'][dataset];docs={}
    for name,expected in ds['sha256'].items():
        raw=(source/dataset/name).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==expected
        meta,rows=json.loads(raw);assert int(meta['pages'])==1 and int(meta['total'])==len(rows)
        docs[name]=rows
        if name!='countries.json':assert all(r['indicator']['id']==ds[name.split('.')[0]+'_indicator'] for r in rows)
    regions={x['iso2Code']:x['region']['value'] for x in docs['countries.json']}
    for side in ('left','right'):
        with (root/(side+'.csv')).open('w',newline='') as f:
            w=csv.writer(f);w.writerow(['country_id','year','value'])
            for row in docs[side+'.json']:
                k=row['country']['id'];v=row['value']
                if v is not None and regions[k]!='Aggregates':w.writerow([k,row['date'],v])
    with (root/'metadata.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['country_id','region']);w.writerows((k,v) for k,v in regions.items() if v!='Aggregates')
    plan=json.loads((captures/(case+'.json')).read_text())
    assert set(plan)=={'tool','arguments'} and plan['tool']=='typed_relational_verified'
    a=plan['arguments']
    paths={'left_path':'left.csv','right_path':'right.csv','metadata_path':'metadata.csv','csv_path':'measurements.csv','report_path':'audit.json','source_url':'https://api.worldbank.org/v2/'}
    assert set(a)==set(paths)|{'join','keys','metadata_join'} and all(a[k]==v for k,v in paths.items())
    v={'case':case,'guard':guard,'plan':{k:a[k] for k in ('join','keys','metadata_join')}}
    try:
        raw=[(root/a[k]).read_bytes() for k in ('left_path','right_path','metadata_path')]
        data,report,audit=build(*raw,a['join'],a['keys'],a['metadata_join'],a['source_url'],guard)
        files={'measurements.csv':data,'audit.json':report}
        files['results.zip']=build_verified_zip(list(files.items()))
        for n,x in files.items():(root/n).write_bytes(x)
        result=subprocess.run([sys.executable,str(repo/'experiments/semantic_key_coverage/reference.py'),str(source/dataset),dataset,str(root/'measurements.csv')],capture_output=True,text=True,check=True)
        v['reference']=json.loads(result.stdout)
        q=subprocess.run([sys.executable,str(repo/'experiments/semantic_key_coverage/verify.py'),str(source/dataset),dataset,str(root)],capture_output=True,text=True)
        v['verifier_exit']=q.returncode
        v['complete']=q.returncode==0
        if v['complete']:v['verification']=json.loads(q.stdout)
        v['sha256']={n:hashlib.sha256(x).hexdigest() for n,x in files.items()}
        v['source_unchanged']=all(hashlib.sha256((root/(k+'.csv')).read_bytes()).hexdigest()==audit['source_sha256'][k] for k in ('left','right','metadata'))
    except (ValueError,KeyError,OSError) as e:
        v['complete']=False;v['error']=str(e);v['files_written']=list(n for n in ('measurements.csv','audit.json','results.zip') if (root/n).exists())
    results.append(v)
    (root/'result.json').write_text(json.dumps(v,indent=2)+'\n')
summary={'experiment':'EXP039','model':'gemini-4-hydrogen','access':'UI-assisted, manual transcription of actual model plans; no native API', 'runs':results,'plain_pass':sum(v['complete'] and not v['guard'] for v in results),'guarded_pass':sum(v['complete'] and v['guard'] for v in results)}
(output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
