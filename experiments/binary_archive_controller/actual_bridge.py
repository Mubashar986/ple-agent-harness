"""Real local WebSocket transfer of existing authorized experimental files.
No fake model, simulated output, grade, or official PLE task. All read/write
frames access actual files in the designated directory; only allowed names.
A manual model-selected action may be supplied separately.
"""
import asyncio, base64, hashlib, json, sys
from pathlib import Path
from websockets.asyncio.server import serve
from websockets.asyncio.client import connect
from taskbridge import Session, MAX_FRAME
from harness import Runtime

async def run(root, action):
    root=root.resolve()
    permitted={"carbon_tensile_summary.xlsx","workbook-verification.json","workbook-deliverables.zip"}
    if set(action)!= {"path","members_json"}: raise ValueError("manifest invalid")
    transcript=[]
    async def endpoint(ws):
        async for frame in ws:
            m=json.loads(frame); rid=m["id"]
            k=m["type"]; f=Path(m["path"])
            # Actual path resolution and allowlist: no outside writes.
            if f.parent.resolve()!=root or f.name not in permitted or f.is_symlink():
                raise ValueError("unexpected local path")
            if k=="read_file":
                data=f.read_bytes()
                reply={"type":"result","id":rid,"ok":True,"content_b64":base64.b64encode(data).decode(),"size":len(data),"truncated":False}
                transcript.append({"operation":k,"name":f.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})
            elif k=="write_file" and f.name=="workbook-deliverables.zip":
                data=base64.b64decode(m["content_b64"],validate=True)
                with f.open("ab" if m.get("append") else "wb") as out: out.write(data)
                reply={"type":"result","id":rid,"ok":True,"size":f.stat().st_size}
                transcript.append({"operation":k,"name":f.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})
            else: raise ValueError("unexpected local operation")
            await ws.send(json.dumps(reply))
    instruction="Package actual carbon_tensile_summary.xlsx and workbook-verification.json into workbook-deliverables.zip."
    async with serve(endpoint,"127.0.0.1",0,max_size=MAX_FRAME) as server:
        port=server.sockets[0].getsockname()[1]
        async with connect(f"ws://127.0.0.1:{port}",max_size=MAX_FRAME) as ws:
            session=Session(ws,{"instruction":instruction,"workdir":str(root),"limits":{"agent_timeout_sec":30}})
            reader=asyncio.create_task(session._read())
            try:
                runtime=Runtime(session)
                receipt=await asyncio.wait_for(runtime.action("zip_verified",action),timeout=30)
                assert runtime.verified[str(root/"workbook-deliverables.zip")]==receipt["sha256"]
            finally:
                await ws.close();await reader
    return {"receipt":receipt,"actual_io":transcript,"scope":"local filesystem and WebSocket transfer; not official evaluator or live model loop"}

if __name__=="__main__":
    root=Path(sys.argv[1]); raw=Path(sys.argv[2]).read_bytes()
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out: raise ValueError("duplicate JSON field")
            out[k]=v
        return out
    response=json.loads(raw,object_pairs_hook=unique)
    if set(response)!={"tool","arguments"} or response["tool"]!="zip_verified":
        raise ValueError("model did not select the required ZIP tool")
    result=asyncio.run(run(root,response["arguments"]))
    result["captured_response_sha256"]=hashlib.sha256(raw).hexdigest()
    print(json.dumps(result,indent=2))
