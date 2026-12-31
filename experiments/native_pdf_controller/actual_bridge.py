"""Real filesystem/WebSocket integration for actual model-selected PDF and ZIP actions."""
import asyncio,base64,hashlib,json,sys
from pathlib import Path
from websockets.asyncio.server import serve
from websockets.asyncio.client import connect
from taskbridge import Session,MAX_FRAME
from harness import Runtime

INSTRUCTION="Create concrete-report.pdf from authorized concrete-measurements.csv columns age_days and strength_mpa. Reference https://doi.org/10.24432/C5PK67. Package exactly concrete-report.pdf into concrete-deliverables.zip. Descriptive only; no design or safety certification."

def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d: raise ValueError("duplicate JSON key")
        d[k]=v
    return d

async def run(root,paths):
    root=root.resolve()
    allowed={"concrete-measurements.csv","concrete-report.pdf","concrete-deliverables.zip"}
    writable=allowed-{"concrete-measurements.csv"}
    events=[]
    async def endpoint(ws):
        async for frame in ws:
            m=json.loads(frame); f=Path(m["path"]); kind=m["type"]
            if f.parent.resolve()!=root or f.name not in allowed or f.is_symlink():
                raise ValueError("unauthorized path")
            if kind=="read_file":
                data=f.read_bytes()
                reply={"type":"result","id":m["id"],"ok":True,"content_b64":base64.b64encode(data).decode(),"size":len(data),"truncated":False}
            elif kind=="write_file" and f.name in writable:
                data=base64.b64decode(m["content_b64"],validate=True)
                with f.open("ab" if m.get("append") else "wb") as out:out.write(data)
                reply={"type":"result","id":m["id"],"ok":True,"size":f.stat().st_size}
            else:raise ValueError("unexpected operation")
            events.append({"operation":kind,"file":f.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})
            await ws.send(json.dumps(reply))
    receipts=[]
    async with serve(endpoint,"127.0.0.1",0,max_size=MAX_FRAME) as ws_server:
        port=ws_server.sockets[0].getsockname()[1]
        async with connect(f"ws://127.0.0.1:{port}",max_size=MAX_FRAME) as ws:
            session=Session(ws,{"instruction":INSTRUCTION,"workdir":str(root),"limits":{"agent_timeout_sec":30}})
            reader=asyncio.create_task(session._read())
            try:
                runtime=Runtime(session)
                for p in paths:
                    raw=p.read_bytes()
                    action=json.loads(raw,object_pairs_hook=unique)
                    if set(action)!={"tool","arguments"} or action["tool"] not in ("numeric_pdf_verified","zip_verified"):
                        raise ValueError("unexpected model action")
                    receipt=await asyncio.wait_for(runtime.action(action["tool"],action["arguments"]),timeout=30)
                    # Record only task-relative paths, no machine path in export.
                    receipt["path"]=Path(receipt["path"]).name
                    receipts.append({"tool":action["tool"],"model_response_sha256":hashlib.sha256(raw).hexdigest(),"receipt":receipt})
            finally:
                await ws.close();await reader
    return {"receipts":receipts,"actual_io":events,"scope":"actual local WebSocket/filesystem; model decisions manually relayed; not official evaluator"}

if __name__=="__main__":
    print(json.dumps(asyncio.run(run(Path(sys.argv[1]),[Path(x) for x in sys.argv[2:]])),indent=2))
