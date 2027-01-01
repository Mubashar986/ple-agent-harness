"""Actual production serve.py entry, loopback real provider proxy and file peer."""
import argparse,asyncio,base64,csv,gzip,hashlib,http.server,io,json,os,socket,subprocess,sys,threading,time,urllib.request,zipfile
from pathlib import Path
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed
p=argparse.ArgumentParser()
for n in ("harness-dir","source-ods","archive-ods","archive-xlsx","source-xlsx","source-view","model","llama-server","run-dir"):p.add_argument("--"+n,type=Path,required=True)

p.add_argument("--provider-timeout",type=int,choices=[90,120],default=120)
p.add_argument("--variant",choices=["baseline","revision"],required=True)
a=p.parse_args()
run=a.run_dir.resolve(); run.mkdir(parents=True,exist_ok=False);root=run/"workspace";root.mkdir()
code=a.harness_dir.resolve()
def digest(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()
assert digest(a.source_ods)=="a189e006488eda830101d685db15c3e1a001befcd82ad34d05daca417df07977"
assert digest(a.source_xlsx)=="44444ea7e84873a0b65471e7ed5181cfc0746e5d0fd064a2f4cb2769d73a8446"
assert digest(a.model)=="7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5"
assert digest(code/"ods_projection.py")=="6dbf95162287fc1a082bad08afa81d631a88273880bd38b9d9906cf7ca1284fa"
assert digest(code/"harness.py")=="eac84320ac67642389a86bf5e421db2664da2d5ef2272fbeaeb4e901536e6104"
assert digest(code/"ods_revision.py")=="0fa451d24587498e7f6731f71689a7b65953e67a9e2b69267ba0071da7be5448"
assert digest(a.archive_xlsx)=="c6a3e32a94f52c507df42111c204c145555e30d2d802c68879ed4382a3c956b9"
assert digest(a.archive_ods)=="8c9cc82cd974ce87da8327b8bfaa759cd3de14baee0254995e025ba984652c29"
assert digest(code/"taskbridge.py")=="2f15766091ff1be44d58128d690177c7756c75e06650a46f706533e6b31b12a6"
assert digest(a.source_view)=="c91db9d1351a81623c23e79d92d76b49b53637c8f6cedebf46dee8ac7ed202d5"
(root/"primary2026.ods").write_bytes(a.source_ods.read_bytes())
(root/"primary2025.ods").write_bytes(a.archive_ods.read_bytes())
(root/"source-view.txt").write_bytes(a.source_view.read_bytes())
source={n:digest(root/n) for n in ["primary2026.ods","primary2025.ods","source-view.txt"]}
outputs={"revision.csv","revision-results.zip"}
from source import HEADERS
instruction='Authorized historical native ODS edition comparison. Compare same historical years between original primary2025.ods (old) and primary2026.ods (new), Table_P1. source-view.txt is an exact unrounded view of the native values for the requested years; use the actual original sources or their provided exact view. Compare release values, not changes in real annual consumption. Preserve original cached strings in source columns; calculate signed new-minus-old exact decimal deltas, canonical plain decimal no unnecessary trailing zero or exponent, zero as 0.\nOld original: primary2025.ods\nNew original: primary2026.ods\nOld headers: '+json.dumps(HEADERS[0])+'\nNew headers: '+json.dumps(HEADERS[1])+'\nYear range: 1990..1999. Output revision.csv, ascending ten years, exact seven headers Year, old_unadjusted, new_unadjusted, delta_unadjusted, old_corrected, new_corrected, delta_corrected. Use respective unadjusted and temperature corrected measures (ktoe), ignore context temperature. No rounding or invented values. Package exactly revision.csv in revision-results.zip.\nRequired outputs: ["revision.csv","revision-results.zip"]\nArchive manifest: {"revision-results.zip":["revision.csv"]}\nFinal handoff: artifact inventory only'

def port():
    with socket.socket() as s:s.bind(("127.0.0.1",0));return s.getsockname()[1]
mp,sp=port(),port()
calls=[];lock=threading.Lock()
class Proxy(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        if self.path!="/v1/chat/completions":self.send_error(404);return
        raw=self.rfile.read(int(self.headers["Content-Length"]))
        with lock:
            n=len(calls)+1;rec={"call":n,"start_monotonic":time.monotonic()};calls.append(rec)
        (run/f"request-{n:02}.json").write_bytes(raw)
        try:
            req=urllib.request.Request(f"http://127.0.0.1:{mp}/v1/chat/completions",raw,{"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=a.provider_timeout+20) as r:
                body=r.read();status=r.status
            (run/f"response-{n:02}.json").write_bytes(body);response=json.loads(body)
            rec.update({"status":status,"usage":response.get("usage"),"tool_calls":response["choices"][0]["message"].get("tool_calls",[])})
            self.send_response(status);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(body)));self.end_headers()
            try:self.wfile.write(body)
            except (BrokenPipeError,ConnectionResetError):rec["client_disconnected"]=True
        except Exception as e:
            rec["error"]=type(e).__name__
            try:self.send_error(502,"actual local provider failed")
            except (BrokenPipeError,ConnectionResetError):pass
        finally:
            rec["elapsed_sec"]=time.monotonic()-rec["start_monotonic"]
            (run/"calls.json").write_text(json.dumps(calls,indent=2))
proxy=http.server.ThreadingHTTPServer(("127.0.0.1",0),Proxy)
threading.Thread(target=proxy.serve_forever,daemon=True).start()
events=[];frames=[];terminals=[]
def persist():
    (run/"actual-io.json").write_text(json.dumps(events,indent=2))
    (run/"protocol-frames.json").write_text(json.dumps(frames,indent=2))
async def peer():
    async with connect(f"ws://127.0.0.1:{sp}",max_size=16<<20,ping_interval=None) as ws:
        await ws.send(json.dumps({"type":"task","instruction":instruction,"workdir":str(root),"limits":{"agent_timeout_sec":420},"mcp_servers":[]}))
        while True:
            try:raw=await asyncio.wait_for(ws.recv(),timeout=425)
            except ConnectionClosed:break
            m=json.loads(raw);k=m["type"]
            if k in ("done","error"):
                terminals.append(m);frames.append(m);persist()
                # Server normally closes after its terminal frame; observe, no injection.
                continue
            if k in ("log","usage"):frames.append(m);persist();continue
            if k not in ("read_file","write_file"):raise ValueError("unexpected operation "+k)
            f=Path(m["path"])
            if f.parent.resolve()!=root or f.name not in set(source)|outputs or f.is_symlink():raise ValueError("unauthorized path")
            if k=="read_file":
                try:
                    data=f.read_bytes()
                except FileNotFoundError:
                    events.append({"operation":k,"file":f.name,"status":"not_found","id":m["id"]})
                    persist()
                    await ws.send(json.dumps({"type":"result","id":m["id"],"ok":False,"error":"requested file does not exist"}))
                    continue
                reply={"type":"result","id":m["id"],"ok":True,"content_b64":base64.b64encode(data).decode(),"size":len(data),"truncated":False}
            else:
                if f.name not in outputs:raise ValueError("source is read-only")
                data=base64.b64decode(m["content_b64"],validate=True)
                with f.open("ab" if m.get("append") else "wb") as out:out.write(data)
                reply={"type":"result","id":m["id"],"ok":True,"size":f.stat().st_size}
            events.append({"operation":k,"file":f.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"id":m["id"]})
            persist();await ws.send(json.dumps(reply))
def wait_http(proc):
    until=time.monotonic()+90
    while time.monotonic()<until:
        if proc.poll() is not None:raise RuntimeError("model server exited")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{mp}/health",timeout=2) as r:
                if r.status==200:return
        except Exception:pass
        time.sleep(1)
    raise TimeoutError("startup")
def wait_server(proc,log):
    until=time.monotonic()+30
    while time.monotonic()<until:
        if proc.poll() is not None:raise RuntimeError("serve.py exited")
        if f"listening on {sp}" in log.read_text(errors="replace"):return
        time.sleep(.2)
    raise TimeoutError("serve.py startup")
env=os.environ.copy()
for k in ("OPENAI_API_KEY","MODEL_API_KEY","HARNESS_ALLOWED_BUILTINS","HARNESS_ADAPTIVE_DISPLAY","HARNESS_NUMERIC_DOCX","HARNESS_DOCX_PROJECT","HARNESS_EVIDENCE_BARRIER","HARNESS_ODT_PROJECT","HARNESS_ODS_JOIN","HARNESS_TYPED_RELATIONAL","HARNESS_ANNUAL_WORKBOOK_BUILDER","HARNESS_ANNUAL_NODE_BIN"):env.pop(k,None)
for k in ("HARNESS_ODS_SOURCE_BINDING","HARNESS_ODS_GROUPED","HARNESS_ODS_JOIN","HARNESS_ODS_REVISION"):env.pop(k,None)
if a.variant=="revision":env["HARNESS_ODS_REVISION"]="1"
env["HARNESS_ALLOWED_BUILTINS"]=json.dumps(["read_text","write_verified","zip_verified"]+(["ods_revision_verified"] if a.variant=="revision" else []))
env.update({"MODEL_NAME":"qwen3-4b-local","OPENAI_BASE_URL":f"http://127.0.0.1:{proxy.server_port}/v1","HARNESS_MAX_CALLS":"6","HARNESS_PROVIDER_TIMEOUT":str(a.provider_timeout),"MAX_OUTPUT_TOKENS":"1024","NO_PROXY":"127.0.0.1,localhost","PORT":str(sp)})
args=[str(a.llama_server.resolve()),"-m",str(a.model.resolve()),"--host","127.0.0.1","--port",str(mp),"--alias","qwen3-4b-local","--ctx-size","4096","--threads","6","--threads-batch","6","--parallel","1","--n-gpu-layers","0","--jinja","--chat-template-kwargs",'{"enable_thinking":false}',"--reasoning-budget","0"]
r={"experiment":"EXP050","variant":a.variant,"provider_timeout":a.provider_timeout,"complete":False,"scope":"Production entry, genuine local provider and real file peer; not official grading"}
procs=[]
try:
    with (run/"model.log").open("wb") as ml,(run/"serve.log").open("wb") as sl:
        model=subprocess.Popen(args,stdout=ml,stderr=subprocess.STDOUT,cwd=run);procs.append(model);wait_http(model)
        server=subprocess.Popen([sys.executable,str(code/"serve.py")],stdout=sl,stderr=subprocess.STDOUT,cwd=code,env=env);procs.append(server);wait_server(server,run/"serve.log")
        start=time.monotonic();asyncio.run(peer());r["task_elapsed_sec"]=time.monotonic()-start
        r["terminal_count"]=len(terminals);r["terminal"]=terminals[0] if len(terminals)==1 else None
        r["source_unchanged"]=all(digest(root/n)==h for n,h in source.items())
        r["native_source_reads"]=[{"file":e["file"],"sha256":e.get("sha256")} for e in events if e["operation"]=="read_file" and e["file"].endswith(".ods")]
        r["both_originals_read"]=all({"file":n,"sha256":source[n]} in r["native_source_reads"] for n in ("primary2025.ods","primary2026.ods"))
        r["archive_source_reads"]=sum(e["file"]=="primary2025.ods" for e in r["native_source_reads"])
        r["read_operations"]=sum(e["operation"]=="read_file" for e in events);r["write_operations"]=sum(e["operation"]=="write_file" for e in events)
        r["provider_attempts"]=len(calls);r["provider_responses"]=sum("status" in c for c in calls);r["tool_calls"]=sum(len(c.get("tool_calls") or []) for c in calls)
        ids={x["id"] for c in calls for x in (c.get("tool_calls") or [])};returned=set()
        for f in run.glob("request-*.json"):
            returned.update(x["tool_call_id"] for x in json.loads(f.read_text())["messages"] if x["role"]=="tool" and x.get("tool_call_id"))
        r["receipt_ids_roundtrip"]=len(ids&returned)
        requests=[json.loads(f.read_text()) for f in sorted(run.glob("request-*.json"))]
        r["advertised_tools"]=[t["function"]["name"] for t in requests[0]["tools"]] if requests else []
        r["revision_schema_required"]=next((t["function"]["parameters"]["required"] for t in requests[0]["tools"] if t["function"]["name"]=="ods_revision_verified"),[]) if requests else []
        r["observed_revision_calls"]=[]
        for c in calls:
            for t in c.get("tool_calls") or []:
                if t["function"]["name"]!="ods_revision_verified":continue
                try:r["observed_revision_calls"].append(json.loads(t["function"]["arguments"]))
                except (ValueError,TypeError):r["observed_revision_calls"].append({"invalid_arguments":True})
        r["native_revision_invoked"]=bool(r["observed_revision_calls"])
        r["menus"]=[[t["function"]["name"] for t in req["tools"]] for req in requests]
        r["controller_archive_events"]=[f for f in frames if f.get("type")=="log" and "controller: packaged" in str(f)]
        r["barrier_errors"]=[{"request":i+1,"tool_call_id":m.get("tool_call_id"),"content":m.get("content")} for i,req in enumerate(requests[-1:],len(requests)-1) for m in req["messages"] if m["role"]=="tool" and "evidence barrier:" in str(m.get("content",""))]
        r["fallback_events"]=[f for f in frames if f.get("type")=="log" and "adaptive display fallback" in str(f)]
        r["unadvertised_calls"]=[{"call":c["call"],"name":t["function"]["name"]} for c in calls if c["call"]<=len(r["menus"]) for t in c.get("tool_calls") or [] if t["function"]["name"] not in r["menus"][c["call"]-1]]
        r["first_request_bytes"]=(run/"request-01.json").stat().st_size if requests else None
        r["prompt_tokens_observed"]=sum((c.get("usage") or {}).get("prompt_tokens",0) for c in calls)
        r["completion_tokens_observed"]=sum((c.get("usage") or {}).get("completion_tokens",0) for c in calls)
        r["usage_returned_responses"]=sum(bool(c.get("usage")) for c in calls)
        if (root/"revision.csv").is_file():
            q=subprocess.run([sys.executable,str(code/"experiments/native_ods_revision/verify.py"),str(a.archive_ods.resolve()),str(a.source_ods.resolve()),str(a.archive_xlsx.resolve()),str(a.source_xlsx.resolve()),str(root)],capture_output=True,text=True)
            (run/"verification.log").write_text(q.stdout+q.stderr);r["verifier_exit"]=q.returncode
            try:r["independent_verification"]=json.loads(q.stdout)
            except ValueError:pass
            r["hashes"]={n:digest(root/n) for n in sorted(outputs) if (root/n).is_file()}
        text=(r.get("terminal") or {}).get("final_message","")
        r["handoff_paths_present"]=all(n in text and r.get("hashes",{}).get(n,"NOTFOUND") in text for n in outputs)
        r["deterministic_inventory"]=text.startswith("Artifact inventory (byte receipts only")
        if r["deterministic_inventory"]:
            inv=json.loads(text.split(": ",1)[1]);r["inventory"]=inv
        r["complete"]=bool(len(terminals)==1 and terminals[0]["type"]=="done" and r.get("verifier_exit")==0 and r["source_unchanged"] and r["handoff_paths_present"] and r["write_operations"]==2 and r["provider_responses"]>=1 and r["deterministic_inventory"])
        r["native_provenance_complete"]=bool(r["complete"] and r["both_originals_read"] and r["native_revision_invoked"])
except Exception as e:r["error"]=f"{type(e).__name__}: {str(e)[:250]}"
finally:
    for proc in reversed(procs):
        proc.terminate()
        try:proc.wait(timeout=8)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
    proxy.shutdown()
    (run/"result.json").write_text(json.dumps(r,indent=2))
print(json.dumps(r,indent=2))
