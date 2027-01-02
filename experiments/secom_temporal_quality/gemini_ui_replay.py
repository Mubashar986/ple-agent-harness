"""Reproduce frozen EXP040 Helium choices, no additional model inference."""
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
def main():
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    source=a.source.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    base=Path(__file__).resolve().parent
    m=json.loads((base/'gemini_ui_rerun.json').read_text())
    for i,k in enumerate(('actual_plan','actual_selection','actual_verdict'),1):
        (out/f'response-{i:02}.json').write_text(json.dumps(m[k],indent=2)+'\n')
    env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'}
    def run(mode,action=None):
        argv=[sys.executable,str(base/'experiment.py'),mode,'--source',str(source),'--out',str(out)]
        if action:argv+=['--action',str(out/action)]
        subprocess.run(argv,env=env,check=True,stdout=subprocess.DEVNULL)
    run('profile');run('train','response-01.json')
    with (out/'pre-test-lock.sha256').open('w') as f:
        for name in ('response-02.json','validation.json','trained.joblib'):
            f.write(hashlib.sha256((out/name).read_bytes()).hexdigest()+'  '+name+'\n')
    run('evaluate','response-02.json')
    r=subprocess.run([sys.executable,str(base/'verify.py'),str(source),str(out)],check=True,capture_output=True,text=True)
    (out/'verification.json').write_text(r.stdout)
    assert json.loads((out/'report.json').read_text())==m['report']
    print(r.stdout)
if __name__=='__main__':main()
