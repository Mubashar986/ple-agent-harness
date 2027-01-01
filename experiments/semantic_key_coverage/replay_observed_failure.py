"""Replay an actual failed primary plan on the same real input, with explicit contract.
This is a deterministic post-observation guard diagnostic, not new model inference."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from typed_relational import build
run=Path(sys.argv[1]);root=run/"workspace";result=json.loads((run/"result.json").read_text())
assert not result["complete"] and not result["coverage_contract"]
calls=json.loads((run/"response-01.json").read_text())["choices"][0]["message"]["tool_calls"]
assert len(calls)==1 and calls[0]["function"]["name"]=="typed_relational_verified"
a=json.loads(calls[0]["function"]["arguments"]);src=[(root/a[k]).read_bytes() for k in ("left_path","right_path","metadata_path")]
raw,audit,_=build(*src,a["join"],a["keys"],a["metadata_join"],a["source_url"],False)
assert raw==(root/a["csv_path"]).read_bytes() and audit==(root/a["report_path"]).read_bytes()
try:
    build(*src,a["join"],a["keys"],a["metadata_join"],a["source_url"],True)
except ValueError as e:
    assert "key coverage contract failed" in str(e)
    print(json.dumps({"observed_plan":{k:a[k] for k in ("join","keys","metadata_join")},"original_bytes_match":True,"guard_rejected_recorded_failure":True,"error":str(e),"writes_performed":0,"new_model_calls":0},indent=2))
else:raise AssertionError("guard accepted previously observed incomplete key coverage")
