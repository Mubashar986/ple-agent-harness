"""Fetch trusted UCI archive and verify pinned bytes, extracting only the inner ZIP."""
import argparse, hashlib, urllib.request, zipfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--dest',type=Path,required=True);a=p.parse_args()
a.dest.mkdir(parents=True,exist_ok=True)
url='https://archive.ics.uci.edu/static/public/501/beijing+multi+site+air+quality+data.zip'
outer_hash='b04da438b2f331ac0ffd45aebdfec0d20d2367feb5f6948c4b1f7ce1191e33c4'
inner_hash='d1b9261c54132f04c374f762f1e5e512af19f95c95fd6bfa1e8ac7e927e3b0b8'
outer=a.dest/'source.zip'
if not outer.exists():
    with urllib.request.urlopen(url,timeout=90) as r: data=r.read(20_000_001)
    if len(data)>20_000_000 or hashlib.sha256(data).hexdigest()!=outer_hash: raise ValueError('Source bytes differ from pinned archive.')
    outer.write_bytes(data)
if hashlib.sha256(outer.read_bytes()).hexdigest()!=outer_hash:raise ValueError('Outer source hash differs.')
with zipfile.ZipFile(outer) as z:
    inner=z.read('PRSA2017_Data_20130301-20170228.zip')
if hashlib.sha256(inner).hexdigest()!=inner_hash:raise ValueError('Inner source hash differs.')
(a.dest/'stations.zip').write_bytes(inner)
print('Pinned archive verified:',inner_hash)
