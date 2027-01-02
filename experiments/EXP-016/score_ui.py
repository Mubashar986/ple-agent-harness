"""Score two captured actual Helium UI responses, not new inference."""
import json,sys,hashlib
from pathlib import Path
from evaluate import audit
from presence_gate import check
root=Path(sys.argv[1]).resolve()
source=root/'source'
assert hashlib.sha256((source/'26septvt.pdf').read_bytes()).hexdigest()=='bb19d8ed7226982052cec4213802b5a14bf865e8c35ff24aba372e97dc8e4834'
assert hashlib.sha256((source/'26septvt.xlsx').read_bytes()).hexdigest()=='d688dc619a07bcbd8956c723e0d615a30905bd303eb7fe7894b2df87e0457e5a'
oracle=json.loads((root/'oracle.json').read_text())
out={}
for name in ['direct','structured']:
    raw=(root/(name+'.json')).read_text()
    out[name]={'audit':audit(raw,oracle),'presence_gate':check(source/'26septvt.pdf',raw),'capture_sha256':hashlib.sha256(raw.encode()).hexdigest()}
out.update({'experiment':'EXP016','access':'free signed-in AI Studio UI, manually captured actual rendered output','model':'gemini-helium','thinking':'High','actual_responses':2,'image_order':{'direct':[4,5,6],'structured':[4,5,6]},'render_dpi':180,'displayed_response_seconds':{'direct':21.5,'structured':25.2},'displayed_conversation_tokens':{'direct':5203,'structured':5218},'image_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(source.glob('page-*.png'))},'source_conflict_rows':len(json.loads((root/'discrepancies.json').read_text())),'official_artifacts':0})
print(json.dumps(out,indent=2))
