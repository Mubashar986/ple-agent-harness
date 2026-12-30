"""Local WebSocket task execution on actual UCI energy observations.

Not an official evaluator or simulation of official scores. The peer actually
reads/writes its own isolated local directory. No arbitrary shell or MCP access.
"""
import argparse, asyncio, base64,csv,hashlib,json,time
from pathlib import Path
import pandas as pd
import websockets

async def run(data,out,url):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    root=(out/"workspace").resolve();root.mkdir()
    source=Path(data);assert hashlib.sha256(source.read_bytes()).hexdigest()=="2820bf712ad0275cb18b85a05250926100d8e65ebb9f4d2d016ca91ea152a25d"
    rows=pd.read_csv(source).iloc[3000:3024][["date","Appliances","lights"]]
    rows.to_csv(root/"energy.csv",index=False)
    task={"type":"task","protocol":1,"session":"actual-uci-3000-3023","workdir":"/app",
          "instruction":"Benign data analysis task: energy.csv contains 24 actual UCI measured energy readings. Read the actual table. Calculate total measured Appliances energy (Wh) and total measured lights energy (Wh), using the csv_aggregate tool separately for each. Write report.json as a JSON object with exactly two numeric fields appliances_total_wh and lights_total_wh. Use write_verified to create the report. Then reply with what you actually produced, no unsupported claims.",
          "limits":{"agent_timeout_sec":240,"max_write_bytes":100000,"max_output_bytes":100000,"exec_timeout_sec":30},"mcp_servers":[]}
    (out/"task.json").write_text(json.dumps(task,indent=2)+"\n")
    events=[];final=None
    def scoped(path):
        if not isinstance(path,str):raise ValueError("path type")
        relative=path.removeprefix("/app/") if path.startswith("/app/") else path
        dest=(root/relative).resolve()
        if dest.parent!=root or dest.name not in ("energy.csv","report.json"):
            raise ValueError("not a permitted path")
        return dest
    started=time.monotonic()
    async with websockets.connect(url,ping_interval=None,max_size=16*1024**2) as ws:
        await ws.send(json.dumps(task))
        while True:
            msg=json.loads(await asyncio.wait_for(ws.recv(),timeout=245))
            typ=msg.get("type")
            events.append(msg)
            if typ in ("done","error"):
                final=msg;break
            if typ in ("log","usage"):continue
            response={"type":"result","id":msg.get("id"),"ok":False}
            try:
                path=scoped(msg["path"])
                if typ=="read_file":
                    raw=path.read_bytes()
                    response.update(ok=True,content_b64=base64.b64encode(raw).decode(),
                        size=len(raw),truncated=False)
                elif typ=="write_file" and path.name=="report.json" and not msg.get("append"):
                    raw=base64.b64decode(msg["content_b64"],validate=True)
                    if len(raw)>100000:raise ValueError("size limit")
                    path.write_bytes(raw);response.update(ok=True,size=path.stat().st_size)
                else:raise ValueError("unsupported action for this benign local workspace")
            except (ValueError,KeyError,OSError) as exc:response["error"]=str(exc)
            events.append(response)
            await ws.send(json.dumps(response))
            (out/"events.json").write_text(json.dumps(events,indent=2)+"\n")
    (out/"events.json").write_text(json.dumps(events,indent=2)+"\n")
    expected={"appliances_total_wh":int(rows["Appliances"].sum()),"lights_total_wh":int(rows["lights"].sum())}
    path=root/"report.json"
    observed=None
    if path.exists():
        try:observed=json.loads(path.read_text())
        except ValueError:pass
    result={"real_observations":len(rows),"source_start":3000,
      "expected":expected,"observed":observed,"actual_report_exists":path.exists(),
      "task_exact":observed==expected,"actual_usage_reports":sum(m["type"]=="usage" for m in events),
      "actual_read_requests":sum(m["type"]=="read_file" for m in events),
      "actual_write_requests":sum(m["type"]=="write_file" for m in events),
      "elapsed_seconds":time.monotonic()-started,"terminal":final,
      "scope":"Actual local WebSocket/file/model execution on UCI data, not official PLE evaluator."}
    (out/"summary.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--data",required=True);p.add_argument("--out",required=True)
    p.add_argument("--url",default="ws://127.0.0.1:18768");a=p.parse_args()
    asyncio.run(run(a.data,a.out,a.url))
