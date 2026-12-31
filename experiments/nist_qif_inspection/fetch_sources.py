from pathlib import Path
import hashlib,subprocess,sys
base='https://raw.githubusercontent.com/usnistgov/smstestbed/968279f14ebe96c03c8877eeb1901cf6b4c8fbab/tdp/mtc/QIF-IncomingInspection/'
files={'PlateResults_20_samples.QIF':'feec308b1de6c3a4f7ee19a69514dd198f5f2e7fc6302685f82e3359d98c5da3','nist_mtc_crada_plate_Origin_Nikon_Touch_MultiSPC-1.xlsx':'ef876ad0ce16fb8c9f7495149e9d3d5a492727c776763a723e6d0e58209dcdc4'}
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
for name,expected in files.items():
    p=out/name
    if not p.exists():subprocess.run(['curl','-fL','--max-time','90',base+name,'-o',str(p)],check=True)
    if hashlib.sha256(p.read_bytes()).hexdigest()!=expected:raise SystemExit('source hash mismatch: '+name)
