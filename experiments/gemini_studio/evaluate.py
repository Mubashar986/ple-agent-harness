import json, hashlib, argparse
from pathlib import Path
import pandas as pd
p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--observed',default=str(Path(__file__).with_name('studio-observed.json')));a=p.parse_args()
data=Path(a.data);assert hashlib.sha256(data.read_bytes()).hexdigest()=="2820bf712ad0275cb18b85a05250926100d8e65ebb9f4d2d016ca91ea152a25d"
df=pd.read_csv(data)
obs=json.loads(Path(a.observed).read_text())
arr=json.loads(obs["raw_response"])
operations={0:"sum",2:"mean",5:"max",8:"sum"}
assert len(arr)==4
rows=[]
for item in arr:
 assert set(item)=={"case","answer"} and type(item["answer"]) in (int,float)
 i=item["case"]; values=df.iloc[i*1500:i*1500+12]["Appliances"]
 expected=float(getattr(values,operations[i])())
 # Verify exact recorded source list appears in the submitted prompt.
 recorded="["+",".join(map(str,values.tolist()))+"]"
 assert recorded in obs["prompt"]
 rows.append({"case":i,"answer":item["answer"],"expected":expected,"correct":abs(item["answer"]-expected)<=0.01})
assert {x["case"] for x in rows}==set(operations)
summary={"actual_model_responses":1,"calculations_correct":sum(x["correct"] for x in rows),"calculations_total":len(rows),"per_case":rows,"comparison_limit":"One batched AI Studio direct response on four selected earlier windows; not identical to Qwen's 12 individual table tasks, not matched benchmark, not PLE."}
print(json.dumps(summary,indent=2))
