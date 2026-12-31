"""An actual loopback model server plus actual filesystem WebSocket harness."""
from pathlib import Path
import argparse,asyncio,base64,hashlib,json,os,socket,subprocess,sys,time,urllib.request
from websockets.asyncio.server import serve
from websockets.asyncio.client import connect

parser=argparse.ArgumentParser(description="Historical hourly/daily count reconciliation on measured public bike data, with artifact contract.")
parser.add_argument("--harness-dir",required=True,type=Path)
parser.add_argument("--source-zip",required=True,type=Path)
parser.add_argument("--model",required=True,type=Path)
parser.add_argument("--llama-server",required=True,type=Path)
parser.add_argument("--run-dir",required=True,type=Path)
cli=parser.parse_args()
CANDIDATE=cli.harness_dir.resolve();ORIGINAL=cli.source_zip.resolve();RUN=cli.run_dir.resolve()
if RUN.exists():raise SystemExit("refuse to overwrite trial")
RUN.mkdir(parents=True);root=RUN/"workspace";root.mkdir()
SOURCES=[root/"hour.csv",root/"day.csv"];HERE=RUN
def digest(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()
assert digest(ORIGINAL)=="b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401"
import zipfile
with zipfile.ZipFile(ORIGINAL) as z:
    for source in SOURCES:source.write_bytes(z.read(source.name))
source_digests={x.name:digest(x) for x in SOURCES}
assert source_digests=={"hour.csv":"e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f","day.csv":"a6bcf826782d3c0fbfdcbeead17cd0884185a0dafe8ff10cd48a874ee7ba18be"}
assert digest(CANDIDATE/"harness.py")=="ac624b3d646a2305854f266a35d8c5566ab6466021f3db97805a56dde67a7bb6"
assert digest(CANDIDATE/"historical_reconciliation.py")=="4f37cace5d2d9dfc057c5cb8f93f038195f03f8541c9713e62dc64867a16e078"
assert digest(CANDIDATE/"historical_regression.py")=="b0545c281ac64d0fdde6b6c9fcb16bbba85deb2c6aa3a94b814d2b0374356c6c"
assert digest(CANDIDATE/"route_optimizer.py")=="f8d330963fd26a4d40957d7f53a5e65b8f98c7b2f64687f45d77a22fe4261353"
assert digest(CANDIDATE/"numeric_report.py")=="e02727a77b93a5ae2b4cbae92848fe26a31e4fc9a6d48f0633e6493521770167"
assert digest(CANDIDATE/"taskbridge.py")=="2f15766091ff1be44d58128d690177c7756c75e06650a46f706533e6b31b12a6"
model=cli.model.resolve()
assert digest(model)=="7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5"
with socket.socket() as sock:
    sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
os.environ.update({"MODEL_NAME":"qwen3-4b-local","OPENAI_BASE_URL":f"http://127.0.0.1:{port}/v1","HARNESS_MAX_CALLS":"6","MAX_OUTPUT_TOKENS":"512","NO_PROXY":"127.0.0.1,localhost"})
for name in ("OPENAI_API_KEY","MODEL_API_KEY"):os.environ.pop(name,None)
sys.path.insert(0,str(CANDIDATE))
import harness,taskbridge
INSTRUCTION='Authorized historical hourly/daily count reconciliation of actual bike rental counts. Use historical_reconciliation_verified with hour.csv and day.csv, outputs bike-monthly.csv and bike-audit.json, cite https://doi.org/10.24432/C5W894. Then package exactly bike-monthly.csv and bike-audit.json in bike-results.zip; exclude sources. Claim completion only after actual verified receipts.\nRequired outputs: ["bike-monthly.csv","bike-audit.json","bike-results.zip"]'

# Instrument only: data returned unmodified to the exact solve function.
call=harness.request_model
calls=[]
def traced(messages,tools):
    idx=len(calls)+1; start=time.monotonic(); rec={"call":idx}
    request_snapshot={"messages":messages,"tools":tools}
    (RUN/f"request-{idx:02d}.json").write_text(json.dumps(request_snapshot,indent=2))
    try:
        response=call(messages,tools)
        rec.update({"elapsed_sec":time.monotonic()-start,"usage":response.get("usage"),"model":response.get("model"),
                    "finish_reason":response["choices"][0].get("finish_reason"),"tool_calls":response["choices"][0]["message"].get("tool_calls") or []})
        (RUN/f"response-{idx:02d}.json").write_text(json.dumps(response,indent=2))
        return response
    except Exception as e:
        rec.update({"elapsed_sec":time.monotonic()-start,"error":type(e).__name__})
        raise
    finally:
        calls.append(rec)
        (RUN/"calls.json").write_text(json.dumps(calls,indent=2))
harness.request_model=traced

events=[]; protocol=[]
def flush():
    (RUN/"actual-io.json").write_text(json.dumps(events,indent=2))
    (RUN/"protocol-events.json").write_text(json.dumps(protocol,indent=2))
async def actual_session():
    allow={x.name for x in SOURCES}|{"bike-monthly.csv","bike-audit.json","bike-results.zip"}
    async def endpoint(ws):
        async for frame in ws:
            m=json.loads(frame);kind=m["type"]
            if kind in ("log","usage"):
                protocol.append(m);flush();continue
            if kind not in ("read_file","write_file"):raise ValueError("unsupported protocol operation")
            f=Path(m["path"])
            if f.parent.resolve()!=root or f.name not in allow or f.is_symlink():raise ValueError("unauthorized path")
            if kind=="read_file":
                data=f.read_bytes()
                reply={"type":"result","id":m["id"],"ok":True,"content_b64":base64.b64encode(data).decode(),"size":len(data),"truncated":False}
            elif f.name not in {x.name for x in SOURCES}:
                data=base64.b64decode(m["content_b64"],validate=True)
                with f.open("ab" if m.get("append") else "wb") as out:out.write(data)
                reply={"type":"result","id":m["id"],"ok":True,"size":f.stat().st_size}
            else:raise ValueError("source is read only")
            events.append({"operation":kind,"file":f.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})
            flush();await ws.send(json.dumps(reply))
    async with serve(endpoint,"127.0.0.1",0,max_size=taskbridge.MAX_FRAME) as server:
        wsport=server.sockets[0].getsockname()[1]
        async with connect(f"ws://127.0.0.1:{wsport}",max_size=taskbridge.MAX_FRAME) as ws:
            s=taskbridge.Session(ws,{"instruction":INSTRUCTION,"workdir":str(root),"limits":{"agent_timeout_sec":420}})
            reader=asyncio.create_task(s._read())
            try:return await asyncio.wait_for(harness.solve(s),timeout=425)
            finally:await ws.close();await reader

binary=cli.llama_server.resolve()
args=[str(binary),"-m",str(model),"--host","127.0.0.1","--port",str(port),"--alias","qwen3-4b-local","--ctx-size","4096","--threads","6","--threads-batch","6","--parallel","1","--n-gpu-layers","0","--jinja","--chat-template-kwargs",'{"enable_thinking":false}',"--reasoning-budget","0"]
(RUN/"server-configuration.json").write_text(json.dumps({"args":args[1:],"mode":"loopback CPU, no external inference"},indent=2))
started=time.monotonic()
result={"scope":"real model and actual local filesystem/WS; not official evaluator","complete":False}
with (RUN/"server.log").open("wb") as log:
    proc=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT,cwd=HERE)
    try:
        until=time.monotonic()+90
        while True:
            if proc.poll() is not None: raise RuntimeError(f"server exit {proc.returncode}")
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health",timeout=2) as r:
                    if r.status==200:break
            except Exception: pass
            if time.monotonic()>until:raise TimeoutError("local startup")
            time.sleep(1)
        result["startup_sec"]=time.monotonic()-started
        task_start=time.monotonic()
        try:result["model_summary"]=asyncio.run(actual_session())
        except Exception as e:result["execution_error"]=f"{type(e).__name__}: {str(e)[:240]}"
        result["task_elapsed_sec"]=time.monotonic()-task_start
        result["source_unchanged"]={x.name:digest(x) for x in SOURCES}==source_digests
        result["actual_model_calls"]=len(calls)
        result["tool_call_count"]=sum(len(c.get("tool_calls") or []) for c in calls)
        # Verify actual receipt round trip using persisted requests and native IDs.
        native_ids={c["id"] for r in calls for c in r.get("tool_calls",[]) if "id" in c}
        reply_ids=set()
        for request in sorted(RUN.glob("request-*.json")):
            reply_ids.update(m["tool_call_id"] for m in json.loads(request.read_text())["messages"] if m["role"]=="tool" and m.get("tool_call_id"))
        result["actual_receipt_roundtrip_ids"]=len(native_ids&reply_ids)
        result["read_operations"]=sum(e["operation"]=="read_file" for e in events)
        result["write_operations"]=sum(e["operation"]=="write_file" for e in events)
        if all((root/p).is_file() for p in ("bike-monthly.csv","bike-audit.json","bike-results.zip")):
            ver=subprocess.run([sys.executable,str(Path(__file__).resolve().parent/"verify.py"),str(ORIGINAL),str(root),"--require-zip"],capture_output=True,text=True)
            (RUN/"verification.log").write_text(ver.stdout+ver.stderr)
            result["independent_verifier_exit"]=ver.returncode
            if ver.returncode==0:
                result["independent_verification"]=json.loads(ver.stdout)
                actual={e["file"]:e["sha256"] for e in events if e["operation"]=="write_file"}
                gate=[]
                observed={}
                for i,e in enumerate(events):
                    if e["operation"]=="write_file":observed[e["file"]]=e["sha256"]
                    elif e["operation"]=="read_file" and e["file"] in observed and observed[e["file"]]==e["sha256"]:
                        paths=[str(root/k) for k,v in observed.items() if any(x["operation"]=="read_file" and x["file"]==k and x["sha256"]==v for x in events[:i+1])]
                        gate.append({"readback":e["file"],"verified_paths":[Path(x).name for x in paths],"contract_complete":harness.output_verified(INSTRUCTION,paths,str(root))})
                result["actual_contract_readback_progress"]=gate
                result["complete"]=bool(result["source_unchanged"] and result["actual_receipt_roundtrip_ids"] and result["write_operations"]==3 and gate[-1]["contract_complete"] and not result["model_summary"].startswith("INCOMPLETE:"))
        else:result["independent_verifier_exit"]=None
    except Exception as e:result["setup_error"]=f"{type(e).__name__}: {str(e)[:240]}"
    finally:
        proc.terminate()
        try:proc.wait(timeout=10)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
        result["total_sec"]=time.monotonic()-started
        (RUN/"result.json").write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
