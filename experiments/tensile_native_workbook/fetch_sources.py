"""Download only two small, open CC BY 4.0 measurement-summary workbooks, checking pinned hashes."""
import hashlib,sys, urllib.request,urllib.parse
from pathlib import Path
target=Path(sys.argv[1]);target.mkdir(parents=True,exist_ok=True)
sources={
 'Carbon 20 mm Results.xlsx':('5cbc89448af25c24a8d0a5f73f24d14b','cbff65ba9240ba85ccf05c24d0a5fc8f86930dc5a7a3d4f409fc6fa7354d574f'),
 'Carbon 30 mm Results.xlsx':('ed58b30e965569b069dd7fbe3e3d092e','b47bc588f0791a865edad075d255b96e3499d0bec343481c54a3c25c4379efab')}
for name,(md5,sha) in sources.items():
 p=target/name
 if p.exists(): data=p.read_bytes()
 else:
  url='https://zenodo.org/records/4033353/files/'+urllib.parse.quote(name)+'?download=1'
  req=urllib.request.Request(url,headers={'User-Agent':'PLE research reproducibility'})
  with urllib.request.urlopen(req,timeout=45) as r: data=r.read(1000000)
 if hashlib.md5(data).hexdigest()!=md5 or hashlib.sha256(data).hexdigest()!=sha:
  raise ValueError('source hash mismatch: '+name)
 if not p.exists(): p.write_bytes(data)
 print(name,len(data),sha)
