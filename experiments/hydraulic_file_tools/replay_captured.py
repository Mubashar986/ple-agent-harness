"""Replay captured real Helium actions against original EXP012 archival data.
Run: python replay_captured.py /path/to/original.zip
Requires numpy, pandas; no model or secrets; no raw source is bundled.
"""
from pathlib import Path
import argparse, shutil, subprocess, sys, tempfile, json
p=Path(__file__).resolve().parent
a=argparse.ArgumentParser(); a.add_argument("archive",type=Path);args=a.parse_args()
archive=args.archive.resolve()
with tempfile.TemporaryDirectory() as tmp:
    q=Path(tmp)
    (q/'sources').mkdir()
    for name in ('prepare.py','engine.py','oracle.py','evaluate.py'):
        shutil.copy(p/name,q/name)
    def run(name,*params):
        return subprocess.check_output([sys.executable,str(q/name),*map(str,params)],text=True)
    run('prepare.py','--archive',archive)
    run('oracle.py','--archive',archive)
    for i in range(1,4):
        run('engine.py','--request',p/'actual'/f'turn{i}.json','--run-dir',q/'replay')
    summary=json.loads(run('evaluate.py','--run-dir',q/'replay'))
    assert summary['passed'] is True and summary['correct_fields']==18
    assert (q/'replay'/'report.json').read_bytes()==(p/'actual'/'report.json').read_bytes()
    print(json.dumps(summary,indent=2))
