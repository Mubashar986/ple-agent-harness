"""Verify the original NIST public-domain ZIP and extract its named STEP member only."""
import argparse,hashlib,zipfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--archive',type=Path,required=True);p.add_argument('--dest',type=Path,required=True);a=p.parse_args()
a.dest.mkdir(parents=True,exist_ok=True)
zsha='ee18b7ff5051614d58eca15fa1aafccbdde493648b52bb3e22cca39d7cf77c37'
isha='74e88ac8e49031a8708bf201447b9a2f68223afae807d38614b9938cc967f97e'
if a.archive.stat().st_size>1_000_000 or hashlib.sha256(a.archive.read_bytes()).hexdigest()!=zsha:raise ValueError('Archive hash mismatch')
with zipfile.ZipFile(a.archive) as z:
    member='NIST Test Artifact_ver3b.step'
    if z.getinfo(member).file_size>1_000_000:raise ValueError('STEP size exceeds bound')
    s=z.read(member)
if hashlib.sha256(s).hexdigest()!=isha:raise ValueError('STEP hash mismatch')
(a.dest/'nominal.step').write_bytes(s)
print('Verified NIST public-domain STEP: '+isha)
