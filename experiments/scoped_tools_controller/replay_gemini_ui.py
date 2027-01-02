"""Replay actual, previously captured ordered UI model proposals via pinned EXP031 Runtime.
No inference; no mock provider, source or receipts. Run inside historical snapshot.
"""
import asyncio,base64,hashlib,json,os,subprocess,sys,zipfile
from pathlib import Path
from websockets.asyncio.server import serve
from websockets.asyncio.client import connect
from taskbridge import Session,MAX_FRAME
from harness import Runtime,TOOLS

INSTRUCTION='Authorized historical measurement completeness audit, research only. Use measurement_audit_verified on AirQualityUCI.csv; semicolon fields, decimal commas, exact -200 missing sentinel; output air-monthly.csv and air-audit.json, cite https://doi.org/10.24432/C59K5F. Then package exactly air-monthly.csv and air-audit.json in air-results.zip; exclude source. Do not impute.\nRequired outputs: ["air-monthly.csv","air-audit.json","air-results.zip"]\nFinal handoff: artifact inventory only'
def digest(b):return hashlib.sha256(b).hexdigest()
def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate key")
        d[k]=v
    return d
async def run(archive,root,actions,variant):
    assert digest(archive.read_bytes())=="d4a64013fb385288a8a48d9d193ca7079b2e1bbddf6f8d458feb8c08ab2b8a2a"
    assert digest(Path("harness.py").read_bytes())=="f710c9f0e293b0c0c1bfb18a3d69d07fea2a9a41264f9b562dfd16c0847c10d3"
    assert digest(Path("taskbridge.py").read_bytes())=="2f15766091ff1be44d58128d690177c7756c75e06650a46f706533e6b31b12a6"
    root.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(archive) as z:src=z.read("AirQualityUCI.csv")
    (root/"AirQualityUCI.csv").write_bytes(src)
    outputs={"air-monthly.csv","air-audit.json","air-results.zip"}
    allowed=outputs|{"AirQualityUCI.csv"}
    events=[]
    async def endpoint(ws):
        async for frame in ws:
            m=json.loads(frame);f=Path(m["path"]);k=m["type"]
            if f.parent.resolve()!=root or f.name not in allowed or f.is_symlink():raise ValueError("unauthorized path")
            if k=="read_file":
                b=f.read_bytes()
                reply={"type":"result","id":m["id"],"ok":True,"content_b64":base64.b64encode(b).decode(),"size":len(b),"truncated":False}
            elif k=="write_file" and f.name in outputs:
                b=base64.b64decode(m["content_b64"],validate=True)
                with f.open("ab" if m.get("append") else "wb") as out:out.write(b)
                reply={"type":"result","id":m["id"],"ok":True,"size":f.stat().st_size}
            else:raise ValueError("unexpected operation")
            events.append({"operation":k,"file":f.name,"bytes":len(b),"sha256":digest(b)})
            await ws.send(json.dumps(reply))
    os.environ.pop("HARNESS_ALLOWED_BUILTINS",None)
    if variant=="scoped":os.environ["HARNESS_ALLOWED_BUILTINS"]=json.dumps(["measurement_audit_verified","zip_verified"])
    result=[]
    async with serve(endpoint,"127.0.0.1",0,max_size=MAX_FRAME) as server:
        async with connect(f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}",max_size=MAX_FRAME) as ws:
            session=Session(ws,{"instruction":INSTRUCTION,"workdir":str(root),"limits":{"agent_timeout_sec":60}})
            reader=asyncio.create_task(session._read())
            try:
                runtime=Runtime(session)
                names=[x["function"]["name"] for x in await runtime.tools()]
                assert len(names)==(2 if variant=="scoped" else 9)
                seq=json.loads(actions.read_bytes(),object_pairs_hook=unique)
                if type(seq)!=list or len(seq)!=2:raise ValueError("proposal count")
                for action in seq:
                    if set(action)!={"tool","arguments"} or action["tool"] not in names:raise ValueError("unadvertised proposal")
                    receipt=await asyncio.wait_for(runtime.action(action["tool"],action["arguments"]),timeout=30)
                    result.append({"tool":action["tool"],"receipt":receipt})
                verified=await runtime.current_receipts()
                assert {Path(x).name for x in verified}==outputs
                inventory=runtime.checkpoint(verified,phase="final_verified_inventory")
            finally:
                await ws.close();await reader
    assert (root/"AirQualityUCI.csv").read_bytes()==src
    assert sum(x["operation"]=="write_file" for x in events)==3
    # Independent pandas and JS graders.
    p=subprocess.run([sys.executable,"experiments/measurement_audit_controller/verify.py",str(archive),str(root),"--require-zip"],check=True,capture_output=True,text=True)
    j=subprocess.run(["node","experiments/measurement_audit_controller/independent.mjs",str(root/"AirQualityUCI.csv"),str(root/"air-monthly.csv")],check=True,capture_output=True,text=True)
    check=json.loads(p.stdout);js=json.loads(j.stdout)
    assert check["checks"]==1305 and js["counts_compared"]==728
    return {"variant":variant,"advertised_tools":names,"captured_proposal_sha256":digest(actions.read_bytes()),"receipts":result,"io":events,"inventory":inventory,"source_unchanged":True,"independent_verification":check,"js_count_verification":js,"output_sha256":{f:digest((root/f).read_bytes()) for f in sorted(outputs)}}
if __name__=="__main__":
    archive,root,actions=[Path(x).resolve() for x in sys.argv[1:4]]
    variant=sys.argv[4]
    assert variant in {"full","scoped"}
    print(json.dumps(asyncio.run(run(archive,root,actions,variant)),indent=2))
