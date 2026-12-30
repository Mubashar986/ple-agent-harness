"""Actual matched LLM inference on measured public UCI data, no simulated records."""
import argparse,csv,hashlib,json,math,statistics,time,urllib.request
from decimal import Decimal
from pathlib import Path
import pandas as pd

OPS={"sum","min","max","mean"}
COLS={"Appliances","lights"}
QUESTIONS=[
 ("Appliances","sum","How many watt-hours did the appliances consume in total across these 12 readings?"),
 ("lights","max","What was the largest recorded lighting energy use in this interval, in Wh?"),
 ("Appliances","mean","Calculate the average appliance energy per reading, in Wh."),
 ("lights","min","What is the lowest measured lighting energy in the listed interval, in Wh?"),
 ("lights","sum","Add up the measured energy used by lights across the interval, in Wh."),
 ("Appliances","max","What was the highest appliance energy reading, in Wh?"),
 ("lights","mean","Find the arithmetic mean of the lighting energy measurements, in Wh."),
 ("Appliances","min","What is the smallest recorded appliance energy reading, in Wh?"),
 ("Appliances","sum","Report total appliance energy across the listed measurement windows, in Wh."),
 ("lights","max","Report the peak light energy reading, in Wh."),
 ("Appliances","mean","What is mean appliance consumption per measurement window in Wh?"),
 ("lights","min","Return the minimum energy used by lights in the displayed readings, in Wh.")
]

def infer(url, system, text):
    payload=json.dumps({"model":"local-qwen","messages":[{"role":"system","content":system},{"role":"user","content":text}],"temperature":0,"max_tokens":80,"stream":False}).encode()
    req=urllib.request.Request(url.rstrip("/")+"/v1/chat/completions",payload,{"Content-Type":"application/json"})
    started=time.monotonic()
    with urllib.request.urlopen(req,timeout=120) as r:
        data=json.load(r)
    return {"raw":data["choices"][0]["message"]["content"],"usage":data.get("usage"),"seconds":time.monotonic()-started,"finish_reason":data["choices"][0].get("finish_reason"),"response_model":data.get("model")}

def extract(raw):
    # Exact one JSON object. No regex guessing or arbitrary execution.
    obj=json.loads(raw.strip())
    if type(obj) is not dict:
        raise ValueError("object expected")
    return obj

def calculator(obj,table):
    if set(obj)!={"operation","column"} or obj["operation"] not in OPS or obj["column"] not in COLS:
        raise ValueError("invalid tool action")
    values=[Decimal(str(row[obj["column"]])) for row in table]
    op=obj["operation"]
    return {"sum":lambda:sum(values),"min":lambda:min(values),"max":lambda:max(values),
            "mean":lambda:sum(values)/len(values)}[op]()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--data",required=True)
    p.add_argument("--url",default="http://127.0.0.1:18767")
    p.add_argument("--out",required=True)
    a=p.parse_args()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=False)
    data=Path(a.data);df=pd.read_csv(data)
    assert hashlib.sha256(data.read_bytes()).hexdigest()=="2820bf712ad0275cb18b85a05250926100d8e65ebb9f4d2d016ca91ea152a25d"
    assert len(df)==19735 and not df[["Appliances","lights"]].isna().any().any()
    results=[]
    for i,(col,op,question) in enumerate(QUESTIONS):
        window=df.iloc[i*1500:i*1500+12][["date","Appliances","lights"]]
        # independent pandas oracle, not passed to model
        expected=float(getattr(window[col],op)())
        rows=window.to_dict(orient="records")
        table=window.to_csv(index=False)
        content=f"Real measured energy readings. Appliances and lights columns are in Wh.\n{table}\nQuestion: {question}"
        for policy in ("direct","tool"):
            system=("Return exactly one JSON object with key answer and numeric value in Wh. No markdown or explanation."
                    if policy=="direct" else
                    'Select an operation and column to answer the question. Return exactly one JSON object with keys operation and column. Operations: sum, min, max, mean. Columns: Appliances, lights. Do not compute the number. No markdown or explanation.')
            obs={"case":i,"start_row":i*1500,"question":question,"policy":policy,"expected":expected,"source_rows":rows,"model":None,"value":None,"status":"error"}
            try:
                obs["model"]=infer(a.url,system,content)
                obj=extract(obs["model"]["raw"])
                if policy=="direct":
                    if set(obj)!={"answer"} or type(obj["answer"]) not in (int,float):
                        raise ValueError("answer must be numeric")
                    value=float(obj["answer"])
                else:
                    obs["action"]=obj
                    value=float(calculator(obj,rows))
                if not math.isfinite(value):
                    raise ValueError("nonfinite answer")
                obs["value"]=value
                obs["status"]="correct" if abs(value-expected)<=0.01 else "wrong"
            except Exception as exc:
                obs["error"]=str(exc)
                obs["status"]="invalid_output" if obs["model"] else "inference_error"
            results.append(obs)
            (out/"results.json").write_text(json.dumps(results,indent=2,allow_nan=False)+"\n")
            print(i,policy,obs["status"],"value",obs["value"],"expected",expected,flush=True)
    summary={}
    for pol in ("direct","tool"):
        rs=[r for r in results if r["policy"]==pol]
        summary[pol]={k:sum(r["status"]==k for r in rs) for k in ("correct","wrong","invalid_output","inference_error")}
        summary[pol]["attempted"]=len(rs)
        summary[pol]["actual_responses"]=sum(r["model"] is not None for r in rs)
        sec=[r["model"]["seconds"] for r in rs if r["model"]]
        summary[pol]["median_seconds"]=statistics.median(sec) if sec else None
        summary[pol]["completion_tokens"]=sum((r["model"].get("usage") or {}).get("completion_tokens",0) for r in rs if r["model"])
    (out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps(summary,indent=2))
if __name__=="__main__":main()
