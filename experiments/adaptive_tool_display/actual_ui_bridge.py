"""Actual historical Runtime using captured Gemini UI proposals. No provider simulation."""
import asyncio,base64,hashlib,json,os,sys
from pathlib import Path
from websockets.asyncio.server import serve
from websockets.asyncio.client import connect
from taskbridge import Session,MAX_FRAME
from harness import Runtime,initial_tool_display,declared_outputs
INSTRUCTION='Authorized historical research only. Produce a one-page descriptive PDF with numeric statistics (count, arithmetic mean, min, max, sample standard deviation) for the columns slump_cm, flow_cm, strength_28d_mpa in slump-measurements.csv. Cite https://doi.org/10.24432/C5FG7D and state no design or safety certification. Save as slump-report.pdf and package exactly slump-report.pdf in slump-deliverables.zip. Exclude source.\nRequired outputs: ["slump-report.pdf","slump-deliverables.zip"]\nFinal handoff: artifact inventory only'
sha=lambda b:hashlib.sha256(b).hexdigest()
def unique(pairs):
 d={}
 for k,v in pairs:
  if k in d:raise ValueError("duplicate key")
  d[k]=v
 return d
async def run(root,variant,plans):
 assert sha(Path("harness.py").read_bytes())=="f66c62947054d5c54fbda13a033043c22206b5d3fd93d7b975aa364841d45623"
 assert sha(Path("taskbridge.py").read_bytes())=="2f15766091ff1be44d58128d690177c7756c75e06650a46f706533e6b31b12a6"
 os.environ.pop("HARNESS_ALLOWED_BUILTINS",None)
 events=[]; receipts=[]
 source=root/"slump-measurements.csv"; src=source.read_bytes()
 allowed={"slump-measurements.csv","slump-report.pdf","slump-deliverables.zip"}
 async def endpoint(ws):
  async for frame in ws:
   m=json.loads(frame); f=Path(m["path"]); k=m["type"]
   if f.parent.resolve()!=root or f.name not in allowed or f.is_symlink():raise ValueError("unauthorized path")
   if k=="read_file":
    b=f.read_bytes();reply={"type":"result","id":m["id"],"ok":True,"content_b64":base64.b64encode(b).decode(),"size":len(b),"truncated":False}
   elif k=="write_file" and f!=source:
    b=base64.b64decode(m["content_b64"],validate=True)
    with f.open("ab" if m.get("append") else "wb") as out:out.write(b)
    reply={"type":"result","id":m["id"],"ok":True,"size":f.stat().st_size}
   else:raise ValueError("unexpected operation")
   events.append({"operation":k,"file":f.name,"bytes":len(b),"sha256":sha(b)})
   await ws.send(json.dumps(reply))
 async with serve(endpoint,"127.0.0.1",0,max_size=MAX_FRAME) as server:
  async with connect(f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}",max_size=MAX_FRAME) as ws:
   session=Session(ws,{"instruction":INSTRUCTION,"workdir":str(root),"limits":{"agent_timeout_sec":60}})
   reader=asyncio.create_task(session._read())
   try:
    runtime=Runtime(session); auth=await runtime.tools()
    displayed=initial_tool_display(auth,INSTRUCTION,declared_outputs(INSTRUCTION,str(root))) if variant=="adaptive" else auth
    names=[x["function"]["name"] for x in displayed]
    assert len(auth)==9 and len(displayed)==(4 if variant=="adaptive" else 9)
    for p in plans:
     raw=p.read_bytes(); a=json.loads(raw,object_pairs_hook=unique)
     if set(a)!={"tool","arguments"} or a["tool"] not in names:raise ValueError("invalid proposal")
     receipt=await asyncio.wait_for(runtime.action(a["tool"],a["arguments"]),timeout=30)
     if "path" in receipt:receipt["path"]=Path(receipt["path"]).name
     receipts.append({"tool":a["tool"],"receipt":receipt,"normalized_response_sha256":sha(raw)})
   finally:
    await ws.close();await reader
 assert source.read_bytes()==src
 return {"variant":variant,"authorized_tools":len(auth),"displayed_tools":names,"receipts":receipts,"actual_io":events,"source_unchanged":True}
if __name__=="__main__":
 print(json.dumps(asyncio.run(run(Path(sys.argv[1]).resolve(),sys.argv[2],[Path(x).resolve() for x in sys.argv[3:]])),indent=2))
