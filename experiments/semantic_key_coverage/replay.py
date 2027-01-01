"""Replay real model-selected plans on exact observed input bytes, not new inference."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from typed_relational import build
from harness import build_verified_zip
def replay(run):
    root=run/"workspace";actions=[];guard=json.loads((run/"result.json").read_text()).get("coverage_contract",False)
    for p in sorted(run.glob("response-*.json")):
        m=json.loads(p.read_text())["choices"][0]["message"]
        for c in m.get("tool_calls") or []:
            if c["function"]["name"]!="typed_relational_verified":continue
            a=json.loads(c["function"]["arguments"])
            try:
                values=[(root/a[k]).read_bytes() for k in ("left_path","right_path","metadata_path")]
                csv,audit,_=build(*values,a["join"],a["keys"],a["metadata_join"],a["source_url"],guard)
                files={a["csv_path"]:csv,a["report_path"]:audit};files["results.zip"]=build_verified_zip(list(files.items()))
                actions.append({"call_id":c["id"],"byte_matches":{n:(root/n).is_file() and (root/n).read_bytes()==v for n,v in files.items()}})
            except (ValueError,KeyError,OSError) as e:actions.append({"call_id":c["id"],"error":str(e)})
    return actions
if __name__=="__main__":print(json.dumps({p.name:replay(p) for p in map(Path,sys.argv[1:])},indent=2))
